// Prints how wide the system lays out a text in its own interface font, in points.
import AppKit
import CoreText

let texts = ["Choose…", "picnics", "All accounts", "New email", "Search mail", "Connect account", "Ensemble des comptes", "Все учётные записи",
             "The quick brown fox jumps over the lazy dog", "0123456789:.,", "AVATAR To We", "…", "."]
let weights: [(String, NSFont.Weight)] = [("400", .regular), ("500", .medium), ("600", .semibold), ("700", .bold)]
for size in [9.0, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 22, 24, 26, 28, 34, 40] {
    for (name, weight) in weights {
        let font = NSFont.systemFont(ofSize: size, weight: weight)
        for (index, text) in texts.enumerated() {
            let line = CTLineCreateWithAttributedString(NSAttributedString(string: text, attributes: [.font: font]) as CFAttributedString)
            print("width", size, name, index, String(format: "%.4f", CTLineGetTypographicBounds(line, nil, nil, nil)))
        }
    }
}
for size in [10.0, 13, 17, 20, 28, 34] {
    for (name, weight) in weights {
        let font = NSFont.systemFont(ofSize: size, weight: weight) as CTFont
        print("font", size, name, CTFontCopyPostScriptName(font), CTFontCopyVariation(font) as Any,
              "ascent", CTFontGetAscent(font), "descent", CTFontGetDescent(font), "leading", CTFontGetLeading(font))
    }
}
let url = CTFontCopyAttribute(NSFont.systemFont(ofSize: 13) as CTFont, kCTFontURLAttribute)
print("file", url as Any)
