// The system's own labels below the rows that Slint has set, and what the system says about its font.
#import <CoreText/CoreText.h>
#import <TargetConditionals.h>
#if TARGET_OS_IOS
#import <UIKit/UIKit.h>
#define Font UIFont
#else
#import <AppKit/AppKit.h>
#define Font NSFont
#endif

struct set { const char *text; double size; int weight; double top, width, height, cut; };
extern void letters_main(void);
extern double letters_room(double size);

static void append(NSString *name, NSString *line) {
    NSString *path = [NSProcessInfo.processInfo.environment[@"OUT"] stringByAppendingPathComponent:name];
    if (![NSFileManager.defaultManager fileExistsAtPath:path])
        [NSFileManager.defaultManager createFileAtPath:path contents:nil attributes:@{NSFilePosixPermissions : @0666}];
    NSFileHandle *file = [NSFileHandle fileHandleForWritingAtPath:path];
    [file seekToEndOfFile];
    [file writeData:[[line stringByAppendingString:@"\n"] dataUsingEncoding:NSUTF8StringEncoding]];
    [file closeFile];
}
void letters_say(const char *line) { append(@"log.txt", @(line)); }

static Font *font_of(double size, int weight) {
#if TARGET_OS_IOS
    CGFloat heavy = weight >= 700 ? UIFontWeightBold : weight >= 600 ? UIFontWeightSemibold : weight >= 500 ? UIFontWeightMedium : UIFontWeightRegular;
#else
    CGFloat heavy = weight >= 700 ? NSFontWeightBold : weight >= 600 ? NSFontWeightSemibold : weight >= 500 ? NSFontWeightMedium : NSFontWeightRegular;
#endif
    return [Font systemFontOfSize:size weight:heavy];
}

/// The axes that a font was given, such as "wght 400".
static NSString *axes_of(CTFontRef font) {
    NSMutableArray *names = [NSMutableArray array];
    NSDictionary *set = CFBridgingRelease(CTFontCopyVariation(font));
    NSArray *axes = CFBridgingRelease(CTFontCopyVariationAxes(font));
    for (NSDictionary *axis in axes) {
        unsigned tag = [axis[(__bridge id)kCTFontVariationAxisIdentifierKey] unsignedIntValue];
        id now = set[@(tag)] ?: axis[(__bridge id)kCTFontVariationAxisDefaultValueKey];
        [names addObject:[NSString stringWithFormat:@"%c%c%c%c %@ (%@ to %@)", tag >> 24, (tag >> 16) & 255, (tag >> 8) & 255, tag & 255, now,
                                                    axis[(__bridge id)kCTFontVariationAxisMinimumValueKey], axis[(__bridge id)kCTFontVariationAxisMaximumValueKey]]];
    }
    return names.count ? [names componentsJoinedByString:@", "] : @"none";
}

#if !TARGET_OS_IOS
/// Draws a line from its left edge, where a text field would keep two points free.
@interface Line : NSView
@property NSAttributedString *line;
@end
@implementation Line
- (BOOL)isFlipped { return YES; }
- (void)drawRect:(NSRect)rect {
    [self.line drawWithRect:self.bounds options:NSStringDrawingUsesLineFragmentOrigin | NSStringDrawingTruncatesLastVisibleLine context:nil];
}
@end
#endif

void letters_row(int index, const struct set *row) {
    Font *font = font_of(row->size, row->weight);
    NSAttributedString *text = [[NSAttributedString alloc] initWithString:@(row->text) attributes:@{NSFontAttributeName : font}];
    CTFontRef native = (__bridge CTFontRef)font;
    NSString *said = @(row->text);
    CTLineRef line = CTLineCreateWithAttributedString((__bridge CFAttributedStringRef)text);
    double width = CTLineGetTypographicBounds(line, NULL, NULL, NULL);
    double below = row->top + letters_room(row->size);
#if TARGET_OS_IOS
    static UIWindow *window;
    for (UIScene *scene in UIApplication.sharedApplication.connectedScenes)
        if (!window && [scene isKindOfClass:UIWindowScene.class]) window = ((UIWindowScene *)scene).windows.firstObject;
    UILabel *label = [UILabel new];
    label.attributedText = text;
    label.textColor = UIColor.blackColor;
    [label sizeToFit];
    label.lineBreakMode = NSLineBreakByTruncatingTail;
    label.frame = CGRectMake(12, below, row->cut > 0 ? row->cut : label.bounds.size.width, label.bounds.size.height);
    [window addSubview:label];
    double line_height = font.lineHeight;
    if (index == 0) append(@"log.txt", [NSString stringWithFormat:@"window 0 0 %g %g scale %g", window.bounds.size.width, window.bounds.size.height, window.screen.scale]);
#else
    static NSWindow *window;
    if (!window) {
        window = NSApp.windows.firstObject;
        window.appearance = [NSAppearance appearanceNamed:NSAppearanceNameAqua];
        double top = NSMaxY(window.screen.frame);
        [window setFrameTopLeftPoint:NSMakePoint(20, top - 40)];
        [window makeKeyAndOrderFront:nil];
        [NSApp activateIgnoringOtherApps:YES];
        NSRect inside = [window contentRectForFrameRect:window.frame];
        append(@"log.txt", [NSString stringWithFormat:@"window %g %g %g %g scale %g", inside.origin.x, top - NSMaxY(inside), inside.size.width, inside.size.height, window.backingScaleFactor]);
    }
    Line *label = [Line new];
    label.line = text;
    label.frame = NSMakeRect(12, below, row->cut > 0 ? row->cut : ceil(width) + 4, ceil(text.size.height) + 2);
    if (!window.contentView.isFlipped) append(@"log.txt", @"the view isn't flipped");
    [window.contentView addSubview:label];
    double line_height = text.size.height;
#endif
    append(@"log.txt", [NSString stringWithFormat:@"row %d | %@ | size %g weight %d top %g below %g | ours %.3f high %.3f | theirs %.3f high %.3f | cut %g ascent %.3f descent %.3f leading %.3f | %@",
                                                  index, said, row->size, row->weight, row->top, below, row->width, row->height, width, line_height, row->cut,
                                                  CTFontGetAscent(native), CTFontGetDescent(native), CTFontGetLeading(native), axes_of(native)]);
    // The fonts that the system takes for letters its own has not.
    for (id run in (__bridge NSArray *)CTLineGetGlyphRuns(line)) {
        NSDictionary *attributes = (__bridge NSDictionary *)CTRunGetAttributes((__bridge CTRunRef)run);
        CTFontRef used = (__bridge CTFontRef)attributes[(__bridge id)kCTFontAttributeName];
        NSURL *file = CFBridgingRelease(CTFontCopyAttribute(used, kCTFontURLAttribute));
        NSString *name = CFBridgingRelease(CTFontCopyPostScriptName(used));
        append(@"fonts.txt", [NSString stringWithFormat:@"%@ | %@ | %@ | %@", said, name, file.path, axes_of(used)]);
    }
    CFRelease(line);
}

void letters_done(void) { append(@"done", @"done"); }

#if TARGET_OS_IOS
@interface LettersSceneDelegate : UIResponder <UIWindowSceneDelegate>
@end
@implementation LettersSceneDelegate
@end
#endif

int main(void) {
    letters_main();
    return 0;
}
