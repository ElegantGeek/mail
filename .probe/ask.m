// clang -framework Foundation -framework CoreText ask.m -o ask
#import <Foundation/Foundation.h>
#import <CoreText/CoreText.h>
static NSString *S(uint32_t c){ return [[NSString alloc] initWithBytes:&c length:4 encoding:NSUTF32LittleEndianStringEncoding]; }
static NSString *asked(CTFontRef base, NSString *all, NSString *part, NSString *lang){
  NSRange r=[all rangeOfString:part options:NSLiteralSearch|NSBackwardsSearch];
  CTFontRef f=lang?CTFontCreateForStringWithLanguage(base,(__bridge CFStringRef)all,CFRangeMake(r.location,r.length),(__bridge CFStringRef)lang)
                  :CTFontCreateForString(base,(__bridge CFStringRef)all,CFRangeMake(r.location,r.length));
  NSString *n=CFBridgingRelease(CTFontCopyFamilyName(f)); CGGlyph g[4]={0}; UniChar u[4]; NSUInteger l=MIN(2,part.length); [part getCharacters:u range:NSMakeRange(0,l)];
  bool cp1=l==2&&CFStringIsSurrogateHighCharacter(u[0]); CTFontGetGlyphsForCharacters(f,u,g,cp1?2:1); CFRelease(f);
  return g[0]?n:[n stringByAppendingString:@"(none)"]; }
static void cascade(CTFontRef b, NSString *title, NSArray *langs){
  NSArray *a=CFBridgingRelease(CTFontCopyDefaultCascadeListForLanguages(b,(__bridge CFArrayRef)langs)); NSMutableArray *n=[NSMutableArray array];
  for(id d in a){ CTFontRef f=CTFontCreateWithFontDescriptor((__bridge CTFontDescriptorRef)d,16,NULL); [n addObject:CFBridgingRelease(CTFontCopyPostScriptName(f))]; CFRelease(f);} 
  printf("CASCADE %s %s: %s\n",title.UTF8String,[langs componentsJoinedByString:@","].UTF8String,[n componentsJoinedByString:@" > "].UTF8String); }
int main(int c,char**v){ @autoreleasepool {
  CTFontRef hn=CTFontCreateWithName(CFSTR("Helvetica Neue"),16,NULL), ui=CTFontCreateUIFontForLanguage(kCTFontUIFontSystem,16,NULL), he=CTFontCreateWithName(CFSTR("Helvetica"),16,NULL), ti=CTFontCreateWithName(CFSTR("Times"),16,NULL);
  printf("SYSTEM %s\n",NSProcessInfo.processInfo.operatingSystemVersionString.UTF8String);
  for(NSArray *l in @[@[@"en"],@[@"ja"],@[@"he"]]){ cascade(hn,@"HelveticaNeue",l); cascade(ui,@"UI",l); }
  for(NSString *n in @[@"Zapf Dingbats",@"Apple Symbols",@"Apple Color Emoji",@"STIX Two Math",@"Menlo",@"Hiragino Sans",@"Lucida Grande",@"Arial Unicode MS",@"PingFang SC",@"LastResort"]){
    CTFontRef f=CTFontCreateWithName((__bridge CFStringRef)n,16,NULL); NSURL *u=CFBridgingRelease(CTFontCopyAttribute(f,kCTFontURLAttribute)); NSString *m=CFBridgingRelease(CTFontCopyFamilyName(f)); printf("FONT %s = %s %s\n",n.UTF8String,m.UTF8String,u.path.UTF8String); CFRelease(f);} 
  NSString *list=[NSString stringWithContentsOfFile:@(v[1]) encoding:NSUTF8StringEncoding error:nil];
  for(NSString *line in [list componentsSeparatedByString:@"\n"]){ if(!line.length)continue; uint32_t cp=(uint32_t)strtoul(line.UTF8String,0,16); NSString *s=S(cp), *t=[s stringByAppendingString:@"\ufe0e"], *e=[s stringByAppendingString:@"\ufe0f"];
    NSString *(^w)(NSString*,NSString*)=^(NSString *a,NSString*b){return [a stringByAppendingString:b];};
    NSArray *o=@[asked(hn,s,s,nil),asked(hn,t,t,nil),asked(hn,e,e,nil),asked(ui,s,s,nil),asked(ui,t,t,nil),asked(he,s,s,nil),asked(ti,s,s,nil),asked(hn,w(@"Love ",s),s,nil),asked(hn,w(@"\u611b\u3059\u308b",s),s,nil),asked(hn,w(@"\u05ea\u05d5\u05d3\u05d4 ",s),s,nil),asked(hn,s,s,@"ja"),asked(hn,s,s,@"zh-Hans")];
    printf("ASK %s\t%s\n",line.UTF8String,[o componentsJoinedByString:@"\t"].UTF8String); }
} return 0; }
