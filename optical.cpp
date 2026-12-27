// Which optical size DirectWrite takes by itself for Windows 11's font, by the widths of a few texts.
#include <windows.h>
#include <dwrite_3.h>
#include <cmath>
#include <cstdio>
#include <iterator>
#pragma comment(lib, "dwrite.lib")

static IDWriteFactory6 *factory;
static IDWriteFontCollection2 *fonts;

static float width_of(const wchar_t *family, const wchar_t *text, float size, float weight, float optical, bool automatic) {
    DWRITE_FONT_AXIS_VALUE axes[2] = {{DWRITE_FONT_AXIS_TAG_WEIGHT, weight}, {DWRITE_FONT_AXIS_TAG_OPTICAL_SIZE, optical}};
    IDWriteTextFormat3 *format = nullptr;
    if (FAILED(factory->CreateTextFormat(family, fonts, axes, optical > 0 ? 2 : 1, size, L"en-us", &format))) return -1;
    format->SetWordWrapping(DWRITE_WORD_WRAPPING_NO_WRAP);
    format->SetAutomaticFontAxes(automatic ? DWRITE_AUTOMATIC_FONT_AXES_OPTICAL_SIZE : DWRITE_AUTOMATIC_FONT_AXES_NONE);
    IDWriteTextLayout *layout = nullptr;
    factory->CreateTextLayout(text, (UINT32)wcslen(text), format, 10000, 1000, &layout);
    DWRITE_TEXT_METRICS metrics = {};
    layout->GetMetrics(&metrics);
    layout->Release();
    format->Release();
    return metrics.widthIncludingTrailingWhitespace;
}

int main() {
    DWriteCreateFactory(DWRITE_FACTORY_TYPE_SHARED, __uuidof(IDWriteFactory6), (IUnknown **)&factory);
    factory->GetSystemFontCollection(FALSE, DWRITE_FONT_FAMILY_MODEL_TYPOGRAPHIC, &fonts);
    const wchar_t *family = L"Segoe UI Variable";
    UINT32 index = 0;
    BOOL exists = FALSE;
    fonts->FindFamilyName(family, &index, &exists);
    printf("Segoe UI Variable: %s\n", exists ? "there" : "MISSING");
    if (!exists) return 1;

    IDWriteFontFamily2 *found = nullptr;
    fonts->GetFontFamily(index, &found);
    printf("fonts in the family: %u\n", found->GetFontCount());
    for (UINT32 i = 0; i < found->GetFontCount(); i++) {
        IDWriteFontFaceReference *plain = nullptr;
        found->GetFontFaceReference(i, &plain);
        IDWriteFontFaceReference1 *reference = nullptr;
        plain->QueryInterface(__uuidof(IDWriteFontFaceReference1), (void **)&reference);
        IDWriteFontFace5 *face = nullptr;
        reference->CreateFontFace(&face);
        DWRITE_FONT_AXIS_VALUE values[8] = {};
        UINT32 count = face->GetFontAxisValueCount();
        face->GetFontAxisValues(values, count);
        IDWriteFontResource *resource = nullptr;
        face->GetFontResource(&resource);
        DWRITE_FONT_AXIS_RANGE ranges[8] = {};
        DWRITE_FONT_AXIS_VALUE defaults[8] = {};
        UINT32 axes = resource->GetFontAxisCount();
        resource->GetFontAxisRanges(ranges, axes);
        resource->GetDefaultFontAxisValues(defaults, axes);
        printf("font %u:", i);
        for (UINT32 a = 0; a < axes; a++) {
            UINT32 tag = ranges[a].axisTag;
            printf(" %c%c%c%c %g..%g default %g here %g;", tag & 255, (tag >> 8) & 255, (tag >> 16) & 255, tag >> 24, ranges[a].minValue,
                   ranges[a].maxValue, defaults[a].value, values[a].value);
        }
        printf("\n");
        if (i == 0) {
            for (float optical : {8.f, 10.5f, 12.f, 15.f, 21.f, 28.f, 36.f}) {
                DWRITE_FONT_AXIS_VALUE wanted[] = {{DWRITE_FONT_AXIS_TAG_OPTICAL_SIZE, optical}};
                IDWriteFontFace5 *sized = nullptr;
                HRESULT made = resource->CreateFontFace(DWRITE_FONT_SIMULATIONS_NONE, wanted, 1, &sized);
                if (FAILED(made)) { printf("no face for %g: %08lx\n", optical, (unsigned long)made); continue; }
                DWRITE_FONT_METRICS1 m;
                sized->GetMetrics(&m);
                printf("metrics at %g: em %u ascent %u descent %u gap %d x %u cap %u\n", optical, m.designUnitsPerEm, m.ascent, m.descent, m.lineGap,
                       m.xHeight, m.capHeight);
                sized->Release();
            }
        }
    }

    const wchar_t *texts[] = {L"Settings", L"Accounts and signatures", L"The quick brown fox jumps over the lazy dog 0123456789", L"Inbox (128)"};
    const float sizes[] = {9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 20, 22, 24, 26, 28, 32, 36, 40, 48, 56, 68};
    const float weights[] = {400, 600};
    for (float weight : weights) {
        for (float size : sizes) {
            float automatic = 0, points = 0, pixels = 0, text_design = 0;
            for (auto text : texts) {
                automatic += width_of(family, text, size, weight, 0, true);
                points += width_of(family, text, size, weight, size * 0.75f, false);
                pixels += width_of(family, text, size, weight, size, false);
                text_design += width_of(family, text, size, weight, 10.5f, false);
            }
            float best = 0, off = 1e9f;
            for (float optical = 4; optical <= 40; optical += 0.25f) {
                float width = 0;
                for (auto text : texts) width += width_of(family, text, size, weight, optical, false);
                if (std::fabs(width - automatic) < off) { off = std::fabs(width - automatic); best = optical; }
            }
            printf("weight %g size %4g: automatic %9.3f | as points %+8.3f | as pixels %+8.3f | the design for text %+8.3f (%+.2f%%) | closest %.2f (off %.3f)\n",
                   weight, size, automatic, points - automatic, pixels - automatic, text_design - automatic, (text_design / automatic - 1) * 100, best, off);
        }
    }
    // The families that other programs name.
    for (auto name : {L"Segoe UI Variable Small", L"Segoe UI Variable Text", L"Segoe UI Variable Display"}) {
        IDWriteFontCollection *all = nullptr;
        ((IDWriteFactory *)factory)->GetSystemFontCollection(&all, FALSE);
        all->FindFamilyName(name, &index, &exists);
        printf("%ls: %s\n", name, exists ? "there" : "missing");
    }
    return 0;
}
