//! Texts that Slint sets in the system's own font, or in the app's with letters that font lacks. The system's own labels stand below them.
use slint::{ComponentHandle, ModelRc, VecModel};
use std::ffi::{CString, c_char, c_double, c_int};
use std::time::Duration;

slint::slint! {
    import "../app.ttf";

    export struct Row { text: string, size: length, weight: int, top: length, cut: length }

    export component Letters inherits Window {
        in property <[Row]> rows;
        in property <bool> asks;
        // Empty for the system's own font.
        in property <string> family;
        callback measured(int, float, float);
        title: "Letters";
        preferred-width: 560px;
        preferred-height: 660px;
        background: white;
        for row[index] in root.rows: Text {
            property <bool> asked: root.asks;
            x: 12px;
            y: row.top;
            text: row.text;
            font-family: root.family;
            width: row.cut > 0px ? row.cut : self.preferred-width;
            overflow: row.cut > 0px ? TextOverflow.elide : TextOverflow.clip;
            font-size: row.size;
            font-weight: row.weight;
            color: black;
            changed asked => { root.measured(index, self.preferred-width / 1px, self.preferred-height / 1px); }
        }
    }
}

/// A text with its size and weight, how far down it stands, how wide and high Slint makes it, and the width it is cut to.
#[repr(C)]
struct Set {
    text: *const c_char,
    size: c_double,
    weight: c_int,
    top: c_double,
    width: c_double,
    height: c_double,
    cut: c_double,
}

unsafe extern "C" {
    fn letters_say(line: *const c_char);
    fn letters_row(index: c_int, row: *const Set);
    fn letters_done();
}

const PHONE: bool = cfg!(target_os = "ios");
const SHORT: &str = "Choose… picnics";
const LONG: &str = "Choose… picnics, All accounts 10:45";

fn page(name: &str) -> Vec<(String, f32, i32, f32)> {
    if name == "own" {
        // Words without a space, which would come from the app's own font.
        let (sizes, cut) = if PHONE {
            ([11., 13., 17., 22., 28.], 17.)
        } else {
            ([10., 11., 13., 17., 26.], 13.)
        };
        let mut rows: Vec<_> = sizes
            .iter()
            .map(|&size| ("Отправленные".to_string(), size, 400, 0.))
            .collect();
        for weight in [500, 600, 700] {
            rows.push(("Отправленные".into(), cut, weight, 0.));
        }
        rows.push(("Λογαριασμοί".into(), cut, 400, 0.));
        for (text, part) in [
            ("Отправленные сообщения", 7.),
            ("Отправленные сообщения", 10.),
            ("Sent messages, sent", 5.),
        ] {
            rows.push((text.into(), cut, 400, cut * part));
        }
        return rows;
    }
    let sizes: &[f32] = if PHONE {
        &[11., 13., 15., 16., 17., 20., 22., 28., 34.]
    } else {
        &[10., 11., 12., 13., 15., 17., 20., 22., 26.]
    };
    let weight = match name {
        "medium" => 500,
        "semibold" => 600,
        "bold" => 700,
        _ => 400,
    };
    if name == "scripts" {
        let texts = [
            "Все учётные записи",
            "Tất cả tài khoản",
            "全部账户 所有帳戶",
            "すべてのアカウント",
            "모든 계정",
            "كل الحسابات",
            "כל החשבונות",
            "ทุกบัญชี",
            "सभी खाते",
            "Όλοι οι λογαριασμοί",
            "→ ⌘ ✓ • 😀",
        ];
        let size = if PHONE { 17. } else { 13. };
        return texts
            .iter()
            .map(|text| (text.to_string(), size, weight, 0.))
            .collect();
    }
    let mut rows: Vec<_> = sizes
        .iter()
        .map(|&size| {
            (
                if size > 20. { SHORT } else { LONG }.into(),
                size,
                weight,
                0.,
            )
        })
        .collect();
    if name == "regular" {
        rows.push((LONG.into(), if PHONE { 17. } else { 13. }, weight, 150.));
    }
    rows
}

/// How much room a line of this size gets. The system's own label stands that much below ours.
#[unsafe(no_mangle)]
extern "C" fn letters_room(size: c_double) -> c_double {
    (size * 1.35).ceil()
}

#[unsafe(no_mangle)]
extern "C" fn letters_main() {
    std::panic::set_hook(Box::new(|panic| {
        let line = CString::new(format!("A PANIC: {panic}")).unwrap();
        unsafe { letters_say(line.as_ptr()) };
    }));
    let name = std::env::var("PAGE").unwrap_or_default();
    let mut top = if PHONE { 66. } else { 10. };
    let rows: Vec<Row> = page(&name)
        .into_iter()
        .map(|(text, size, weight, cut)| {
            let row = Row {
                text: text.into(),
                size,
                weight,
                top,
                cut,
            };
            top += 2. * letters_room(size.into()) as f32 + 6.;
            row
        })
        .collect();
    let letters = Letters::new().unwrap();
    letters.set_rows(ModelRc::new(VecModel::from(rows.clone())));
    if name == "own" {
        letters.set_family("Google Sans Flex".into());
    }
    let count = rows.len();
    letters.on_measured(move |index, width, height| {
        let row = &rows[index as usize];
        let text = CString::new(row.text.as_str()).unwrap();
        let set = Set {
            text: text.as_ptr(),
            size: row.size.into(),
            weight: row.weight,
            top: row.top.into(),
            width: width.into(),
            height: height.into(),
            cut: row.cut.into(),
        };
        unsafe { letters_row(index, &set) };
        if index as usize + 1 == count {
            slint::Timer::single_shot(Duration::from_millis(600), || unsafe { letters_done() });
        }
    });
    let weak = letters.as_weak();
    slint::Timer::single_shot(Duration::from_millis(1500), move || {
        weak.unwrap().set_asks(true)
    });
    letters.run().unwrap();
}
