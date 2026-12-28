// Copyright © SixtyFPS GmbH <info@slint.dev>
// SPDX-License-Identifier: GPL-3.0-only OR LicenseRef-Slint-Royalty-free-2.0 OR LicenseRef-Slint-Software-3.0

use std::{cell::RefCell, collections::HashMap, ptr::NonNull, rc::Weak};

use block2::RcBlock;
use objc2_foundation::{
    NSNotification, NSNotificationCenter, NSNumber, NSOperationQueue, NSPoint, NSRect, NSSize,
    NSValue,
};
use objc2_ui_kit::{UICoordinateSpace, UIScreen, UIViewAnimationCurve};
use raw_window_handle::HasWindowHandle;
use winit::window::WindowId;

use crate::winitwindowadapter::WinitWindowAdapter;

pub(crate) struct KeyboardNotifications(
    [objc2::rc::Retained<objc2::runtime::ProtocolObject<dyn objc2_foundation::NSObjectProtocol>>;
        3],
);

impl Drop for KeyboardNotifications {
    fn drop(&mut self) {
        for notification_object in &self.0 {
            unsafe {
                objc2_foundation::NSNotificationCenter::defaultCenter()
                    .removeObserver(notification_object.as_ref());
            }
        }
    }
}

pub(crate) fn register_keyboard_notifications(
    active_windows: Weak<RefCell<HashMap<WindowId, Weak<WinitWindowAdapter>>>>,
) -> KeyboardNotifications {
    let event_block = RcBlock::new(move |notification: NonNull<NSNotification>| {
        if let Some(active_windows) = active_windows.upgrade() {
            handle_keyboard_notification(
                unsafe { notification.as_ref() },
                active_windows.borrow().values(),
            );
        }
    });
    let default_center = NSNotificationCenter::defaultCenter();
    let main_queue = NSOperationQueue::mainQueue();
    KeyboardNotifications(unsafe {
        [
            objc2_ui_kit::UIKeyboardWillShowNotification,
            objc2_ui_kit::UIKeyboardWillHideNotification,
            objc2_ui_kit::UIKeyboardWillChangeFrameNotification,
        ]
        .map(|name| {
            default_center.addObserverForName_object_queue_usingBlock(
                Some(name),
                None,
                Some(&main_queue),
                &event_block,
            )
        })
    })
}

pub(super) fn rect_intersects(r1: NSRect, r2: NSRect) -> bool {
    r1.origin.x < r2.origin.x + r2.size.width
        && r1.origin.x + r1.size.width > r2.origin.x
        && r1.origin.y < r2.origin.y + r2.size.height
        && r1.origin.y + r1.size.height > r2.origin.y
}

fn handle_keyboard_notification<'a>(
    notification: &NSNotification,
    windows: impl IntoIterator<Item = &'a Weak<WinitWindowAdapter>>,
) -> Option<()> {
    let user_info = notification.userInfo()?;
    let is_local = user_info
        .objectForKey(unsafe { objc2_ui_kit::UIKeyboardIsLocalUserInfoKey })?
        .downcast::<NSNumber>()
        .ok()?
        .as_bool();
    if !is_local {
        return Some(());
    }
    let screen = notification.object()?.downcast::<UIScreen>().ok()?;
    let coordinate_space = screen.coordinateSpace();

    let frame_end = unsafe {
        user_info
            .objectForKey(objc2_ui_kit::UIKeyboardFrameEndUserInfoKey)?
            .downcast::<NSValue>()
            .ok()?
            .rectValue()
    };
    let animation_duration = user_info
        .objectForKey(unsafe { objc2_ui_kit::UIKeyboardAnimationDurationUserInfoKey })?
        .downcast::<NSNumber>()
        .ok()?
        .as_f64();
    let curve = UIViewAnimationCurve(
        user_info
            .objectForKey(unsafe { objc2_ui_kit::UIKeyboardAnimationCurveUserInfoKey })?
            .downcast::<NSNumber>()
            .unwrap()
            .as_isize(),
    );

    let name = notification.name();
    let hides = name.isEqualToString(unsafe { objc2_ui_kit::UIKeyboardWillHideNotification });
    // One that shows changes its frame as well.
    if hides || name.isEqualToString(unsafe { objc2_ui_kit::UIKeyboardWillChangeFrameNotification })
    {
        for adapter in windows.into_iter() {
            let adapter = adapter.upgrade()?;
            let raw_window_handle::RawWindowHandle::UiKit(window_handle) =
                adapter.winit_window()?.window_handle().ok()?.as_raw()
            else {
                continue;
            };
            let view = unsafe { &*(window_handle.ui_view.as_ptr() as *const objc2_ui_kit::UIView) };
            let in_window = |frame| view.convertRect_fromCoordinateSpace(frame, &coordinate_space);
            let told = in_window(frame_end);
            // A keyboard that hides can still name the place it had, and a frame without an area
            // names none.
            let shows = !hides && !told.is_empty() && rect_intersects(view.bounds(), told);
            let below_screen = |keyboard: NSRect| {
                NSRect::new(
                    NSPoint::new(keyboard.min().x, in_window(coordinate_space.bounds()).max().y),
                    NSSize::new(keyboard.size.width, 0.),
                )
            };
            adapter.with_keyboard_curve_sampler(|kcs| {
                // It moves on from where it shows. The place that iOS says it comes from can be
                // wrong, and iOS 27 names none.
                let begin = kcs.shown_at();
                let end = if shows { told } else { begin.map_or(NSRect::ZERO, below_screen) };
                // iOS can tell of a movement more than once, also while it is under way.
                if !kcs.goes_to(end) {
                    let begin = begin.unwrap_or(if shows { below_screen(end) } else { end });
                    kcs.start(animation_duration, curve, begin, end);
                }
            });
        }
    }

    Some(())
}
