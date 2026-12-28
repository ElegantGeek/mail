// Copyright © SixtyFPS GmbH <info@slint.dev>
// SPDX-License-Identifier: GPL-3.0-only OR LicenseRef-Slint-Royalty-free-2.0 OR LicenseRef-Slint-Software-3.0

// Tells a window which part of it the on-screen keyboard covers. UIKit lays a
// view out behind the keyboard by the keyboard's layout guide, and animates it
// together with the keyboard. So its layer tells where the keyboard is in each
// frame, also while the device turns or in a window that can be moved.

// cSpell: ignore Subview Superview

use std::cell::Cell;
use std::rc::Weak;

use i_slint_core::platform::WindowAdapter as _;
use objc2::rc::Retained;
use objc2::{DefinedClass, MainThreadOnly, define_class, msg_send};
use objc2_foundation::{NSArray, NSRect};
use objc2_quartz_core::CAMediaTiming as _;
use objc2_ui_kit::{NSLayoutConstraint, UIView, UIViewAutoresizing};

use crate::winitwindowadapter::WinitWindowAdapter;

struct KeyboardAreaIvars {
    window_adapter: Weak<WinitWindowAdapter>,
    /// Lies behind the keyboard.
    covered: Retained<UIView>,
    /// Whether the keyboard moved since the window was last told of its place.
    moved: Cell<bool>,
}

define_class!(
    // Fills the window, so that UIKit lays out this view for the keyboard and
    // not winit's own, which takes each layout for a new size of the window.
    #[unsafe(super = UIView)]
    #[thread_kind = MainThreadOnly]
    #[ivars = KeyboardAreaIvars]
    struct KeyboardArea;

    impl KeyboardArea {
        #[unsafe(method(layoutSubviews))]
        fn layout_subviews(&self) {
            // An animation begins at the time that its layer has by then.
            self.ivars().covered.layer().setTimeOffset(0.);
            let _: () = unsafe { msg_send![super(self), layoutSubviews] };
            self.ivars().moved.set(true);
            if let Some(adapter) = self.ivars().window_adapter.upgrade() {
                adapter.request_redraw();
            }
        }
    }
);

/// Follows the on-screen keyboard for as long as it lives.
pub(crate) struct KeyboardTracker(Retained<KeyboardArea>);

impl KeyboardTracker {
    pub(crate) fn new(content_view: &UIView, window_adapter: Weak<WinitWindowAdapter>) -> Self {
        let mtm = content_view.mtm();
        let covered = UIView::new(mtm);
        covered.setTranslatesAutoresizingMaskIntoConstraints(false);

        let area = KeyboardArea::alloc(mtm).set_ivars(KeyboardAreaIvars {
            window_adapter,
            covered: covered.clone(),
            moved: Cell::new(false),
        });
        let area: Retained<KeyboardArea> =
            unsafe { msg_send![super(area), initWithFrame: content_view.bounds()] };
        area.setAutoresizingMask(
            UIViewAutoresizing::FlexibleWidth | UIViewAutoresizing::FlexibleHeight,
        );
        area.setUserInteractionEnabled(false);
        area.addSubview(&covered);
        content_view.addSubview(&area);

        let keyboard = area.keyboardLayoutGuide();
        // While no keyboard shows, the guide lies at the end of the window and
        // not at that of the safe area.
        keyboard.setUsesBottomSafeArea(false);
        NSLayoutConstraint::activateConstraints(
            &NSArray::from_retained_slice(&[
                covered.topAnchor().constraintEqualToAnchor(&keyboard.topAnchor()),
                covered.bottomAnchor().constraintEqualToAnchor(&area.bottomAnchor()),
                covered.leadingAnchor().constraintEqualToAnchor(&area.leadingAnchor()),
                covered.trailingAnchor().constraintEqualToAnchor(&area.trailingAnchor()),
            ]),
            mtm,
        );
        Self(area)
    }

    /// The part of the window that the keyboard covers in the frame that shows
    /// after `ahead` seconds, and whether it moves on after that. `None` if it
    /// is where it was.
    pub(crate) fn covered_part(&self, ahead: f64) -> Option<(NSRect, bool)> {
        let ivars = self.0.ivars();
        if !ivars.moved.get() {
            return None;
        }
        let layer = ivars.covered.layer();
        let moves = layer.animationKeys().is_some_and(|keys| !keys.is_empty());
        ivars.moved.set(moves);
        layer.setTimeOffset(if moves { ahead } else { 0. });
        // The view itself has the place at which the animation ends.
        let shown = unsafe { layer.presentationLayer() }.filter(|_| moves).unwrap_or(layer);
        let mut part = self.0.bounds();
        part.origin.y = shown.frame().origin.y.max(0.);
        part.size.height -= part.origin.y;
        // The end of the window lies inside it once the device is turned.
        Some((if part.size.height > 0. { part } else { NSRect::ZERO }, moves))
    }
}

impl Drop for KeyboardTracker {
    fn drop(&mut self) {
        self.0.removeFromSuperview();
    }
}
