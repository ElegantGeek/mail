use super::*;
use crate::email_document::append_escaped;
use crate::remote::{ResourceState, resource_key};
use blitz_dom::node::Marker;
use std::{collections::HashMap, ops::Range};
use style::computed_values::{unicode_bidi::T as UnicodeBidi, visibility::T as Visibility};
use style::values::computed::LengthPercentage;
use style::values::generics::length::{MaxSize, Size};

fn reads_rtl(node: &blitz_dom::Node) -> bool {
    if let Some(inline) = node
        .element_data()
        .and_then(|e| e.inline_layout_data.as_ref())
    {
        return inline.layout.is_rtl();
    }
    node.primary_styles()
        .is_some_and(|s| !s.writing_mode.is_bidi_ltr())
}

pub(super) fn visible(node: &blitz_dom::Node) -> bool {
    node.primary_styles().is_none_or(|style| {
        !style.clone_display().is_none() && style.clone_visibility() == Visibility::Visible
    })
}
/// Elements that hold no text of the message.
fn metadata(node: &blitz_dom::Node) -> bool {
    node.element_data().is_some_and(|e| {
        matches!(
            e.name.local.as_str(),
            "head" | "style" | "script" | "title" | "template"
        )
    })
}
fn excluded(node: &blitz_dom::Node) -> bool {
    metadata(node) || !visible(node)
}
fn boundary(output: &mut String, count: usize) {
    while output.ends_with(' ') || output.ends_with('\t') {
        output.pop();
    }
    if !output.is_empty() {
        let existing = output.chars().rev().take_while(|c| *c == '\n').count();
        for _ in existing..count {
            output.push('\n');
        }
    }
}
/// The message's text. Plain text has no summary to open a closed section
/// with, so it shows what the section holds, as mail clients without
/// collapsible sections do.
pub(super) fn plain_text(document: &HtmlDocument) -> String {
    text_under(document, document.root_node().id, None, true)
}
/// The text under `root` that the reader shows.
pub(super) fn subtree_text(document: &HtmlDocument, root: NodeId) -> String {
    text_under(document, root, None, false)
}
/// Text that a CSS image has taken the place of is still read aloud and
/// quoted, as this follows the document. CSS Generated Content calls it
/// suppressed, but behind a logo it is mostly the name the logo shows. Search,
/// selection and links follow the layout, which doesn't have it.
fn text_under(
    document: &HtmlDocument,
    root: NodeId,
    without: Option<NodeId>,
    closed_sections: bool,
) -> String {
    let mut output = String::new();
    let mut stack = vec![(root, false, false)];
    while let Some((id, end, pre)) = stack.pop() {
        let Some(node) = document.get_node(id) else {
            continue;
        };
        if metadata(node)
            || without == Some(id)
            // Text right inside a section has no box of its own to be hidden.
            || (!closed_sections && details::hidden_by_closed_section(document, id))
            || (!visible(node)
                && !(closed_sections && details::hidden_by_closed_section(document, id)))
        {
            continue;
        }
        let tag = node
            .element_data()
            .map(|e| e.name.local.as_str())
            .unwrap_or("");
        let block = matches!(
            tag,
            "p" | "div"
                | "section"
                | "article"
                | "blockquote"
                | "h1"
                | "h2"
                | "h3"
                | "h4"
                | "h5"
                | "h6"
                | "ul"
                | "ol"
                | "pre"
        );
        if end {
            if block {
                boundary(&mut output, 2);
            } else if matches!(tag, "li" | "tr") {
                boundary(&mut output, 1);
            } else if matches!(tag, "td" | "th") {
                output.push('\t');
            }
            continue;
        }
        if block {
            boundary(&mut output, 2);
        }
        if tag == "br" {
            output.push('\n');
        }
        if tag == "li" {
            boundary(&mut output, 1);
            output.push_str("• ");
        }
        if tag == "img"
            && let Some(alt) = node.data.attr(local_name!("alt"))
        {
            output.push_str(alt);
        }
        if let Some(text) = node.text_data() {
            if pre {
                output.push_str(&text.content);
            } else {
                for c in text.content.chars() {
                    if c.is_whitespace() {
                        if !output.is_empty() && !output.ends_with(char::is_whitespace) {
                            output.push(' ');
                        }
                    } else {
                        output.push(c);
                    }
                }
            }
        }
        stack.push((id, true, pre));
        stack.extend(
            node.children
                .iter()
                .rev()
                .map(|id| (*id, false, pre || tag == "pre")),
        );
    }
    output.trim().to_owned()
}

/// Whether the rows that are no links hold all of the text that shows, once.
fn hold_all<'a>(rows: impl IntoIterator<Item = &'a crate::ReaderItem>, shown: &str) -> bool {
    shown.is_empty()
        || rows
            .into_iter()
            .filter(|item| item.url.is_empty())
            .flat_map(|item| item.name.as_str().split_whitespace())
            .eq(shown.split_whitespace())
}

fn is_action(item: &crate::ReaderItem) -> bool {
    !item.url.is_empty() || item.kind == "section"
}

impl GpuEmailRenderer {
    pub fn reader_items(&self) -> Vec<crate::ReaderItem> {
        let Some(email) = &self.email else {
            return vec![];
        };
        let sections = details::sections(&email.document);
        let mut items = Vec::new();
        // The button of what the message repeats, and how many rows are in
        // the section that it opens.
        let quote = quotes::section(&email.document);
        let mut button = None;
        let mut quoted = 0;
        email.document.visit(|id, node| {
            let chain = email.document.node_chain(id);
            if !visible(node)
                || chain
                    .iter()
                    .any(|id| email.document.get_node(*id).is_some_and(excluded))
                // A summary is one button, so nothing inside it is listed apart.
                || chain[1..]
                    .iter()
                    .any(|&id| details::summarized_section(&email.document, id).is_some())
            {
                return;
            }
            if let Some((section, open)) = details::summarized_section(&email.document, id) {
                let repeated = quote == Some(section);
                if repeated {
                    button = Some(items.len());
                } else if quote.is_some_and(|quote| chain.contains(&quote)) {
                    quoted += 1;
                }
                items.push(crate::ReaderItem {
                    name: if repeated {
                        (&*quotes::name()).into()
                    } else {
                        subtree_text(&email.document, id).into()
                    },
                    kind: "section".into(),
                    rtl: reads_rtl(node),
                    section: sections
                        .iter()
                        .position(|&listed| listed == section)
                        .unwrap_or_default() as i32,
                    open,
                    y: node.absolute_position(0.0, 0.0).y * self.zoom,
                    ..Default::default()
                });
                return;
            }
            let Some(e) = node.element_data() else {
                return;
            };
            let tag = e.name.local.as_str();
            let semantic = matches!(
                tag,
                "p" | "h1"
                    | "h2"
                    | "h3"
                    | "h4"
                    | "h5"
                    | "h6"
                    | "li"
                    | "tr"
                    | "img"
                    | "a"
                    | "pre"
                    | "blockquote"
            );
            let inline_root = e
                .inline_layout_data
                .as_ref()
                .filter(|inline| !inline.text.trim().is_empty());
            // A quote made up of blocks already has one row per child.
            // Adding its whole subtree again would lose their directions.
            if (!semantic || tag == "blockquote") && inline_root.is_none() {
                return;
            }
            // Nested anchors are separate actionable records; paragraphs keep
            // their complete sentence for a useful reading order.
            let name = if semantic {
                subtree_text(&email.document, id)
            } else {
                let inline = inline_root.unwrap();
                inline
                    .document_text(0..inline.text.len())
                    .unwrap()
                    .into_owned()
            };
            if name.is_empty() {
                return;
            }
            let url = if tag == "a" {
                node.data
                    .attr(local_name!("href"))
                    .and_then(browser_url)
                    .unwrap_or_default()
            } else {
                String::new()
            };
            quoted += usize::from(quote.is_some_and(|quote| chain.contains(&quote)));
            items.push(crate::ReaderItem {
                name: name.into(),
                rtl: reads_rtl(node),
                url: url.into(),
                kind: (if tag.starts_with('h') {
                    "heading"
                } else if tag == "img" {
                    "image"
                } else {
                    tag
                })
                .into(),
                y: node.absolute_position(0.0, 0.0).y * self.zoom,
                ..Default::default()
            });
        });
        let document = &email.document;
        let root = document.root_node().id;
        let Some((quote, button)) = quote.zip(button) else {
            let shown = subtree_text(document, root);
            if !hold_all(items.iter(), &shown) {
                self.put_all_first(document, &mut items, &shown, |_| true);
            }
            return items;
        };
        // What the message repeats is checked apart, so that its rows come
        // after its button and the button stays where it is.
        let mut after = items.split_off(button + 1 + quoted);
        let mut repeated = items.split_off(button + 1);
        let button = items.pop();
        let shown = text_under(document, root, Some(quote), false);
        if !hold_all(items.iter().chain(&after), &shown) {
            after.retain(is_action);
            self.put_all_first(document, &mut items, &shown, |id| {
                !document.node_chain(id).contains(&quote)
            });
        }
        let shown = subtree_text(document, quote);
        if !hold_all(repeated.iter(), &shown) {
            self.put_all_first(document, &mut repeated, &shown, |id| {
                document.node_chain(id).contains(&quote)
            });
        }
        items.extend(button);
        items.append(&mut repeated);
        items.append(&mut after);
        items
    }
    /// Puts one row for each paragraph that `within` takes before the rows of
    /// links and sections, which are all that is left of the others. Mixed
    /// inline/block containers can leave visible text in an anonymous layout
    /// box with no semantic element of its own, and rows built only from
    /// retained element layouts would silently omit that text.
    fn put_all_first(
        &self,
        document: &HtmlDocument,
        rows: &mut Vec<crate::ReaderItem>,
        shown: &str,
        within: impl Fn(NodeId) -> bool,
    ) {
        let mut paragraphs: Vec<_> = self
            .unit_order
            .iter()
            .filter(|&&id| within(id))
            .filter_map(|&id| {
                let inline = text::inline(document, id)?;
                let name = inline.document_text(0..inline.text.len())?;
                (!name.trim().is_empty()).then(|| crate::ReaderItem {
                    name: name.as_ref().into(),
                    rtl: inline.layout.is_rtl(),
                    kind: "text".into(),
                    ..Default::default()
                })
            })
            .collect();
        if !hold_all(&paragraphs, shown) {
            // Image descriptions and list markers may have no layout
            // text. Keep them and resolve each line independently.
            paragraphs = shown
                .lines()
                .filter(|s| !s.trim().is_empty())
                .map(|line| crate::ReaderItem {
                    rtl: unicode_bidi::get_base_direction(line) == unicode_bidi::Direction::Rtl,
                    name: line.into(),
                    kind: "text".into(),
                    ..Default::default()
                })
                .collect();
        }
        rows.retain(is_action);
        paragraphs.append(rows);
        *rows = paragraphs;
    }
    pub fn plain_text(&self) -> String {
        self.email
            .as_ref()
            .map(|e| plain_text(&e.document))
            .unwrap_or_default()
    }
    pub fn link_at(&self, x: f32, y: f32) -> Option<String> {
        let email = self.email.as_ref()?;
        let hit = email.document.hit(x / self.zoom, y / self.zoom)?;
        anchor_url_for_node(&email.document, hit.node_id)
    }
    /// What the link at a point shows, as `EmailLink::text` has it.
    pub fn link_text_at(&self, x: f32, y: f32) -> String {
        self.email
            .as_ref()
            .and_then(|email| {
                let hit = email.document.hit(x / self.zoom, y / self.zoom)?;
                let anchor = anchor_for_node(&email.document, hit.node_id)?;
                Some(subtree_text(&email.document, anchor))
            })
            .unwrap_or_default()
    }
    /// Whether text is drawn at a point, rather than an image or empty space.
    pub fn text_at(&self, x: f32, y: f32) -> bool {
        self.email
            .as_ref()
            .and_then(|email| email.document.hit(x / self.zoom, y / self.zoom))
            .is_some_and(|hit| hit.is_text)
    }
    /// The attachment that the image at a point shows, or would if it could
    /// be shown, when it is one of the message's own.
    pub fn image_at(&self, x: f32, y: f32) -> Option<i64> {
        let email = self.email.as_ref()?;
        let shown = email
            .document
            .hit(x / self.zoom, y / self.zoom)
            .and_then(|hit| email.document.get_node(hit.node_id))
            .filter(|node| node.data.is_element_with_tag_name(&local_name!("img")));
        match shown {
            Some(node) => attachment(node),
            None => self.missing_image_at(x, y, |node, _| attachment(node)),
        }
    }
    /// The web address of the image at a point that was loaded and can't be
    /// shown. One that wasn't allowed to load has none here, so its server
    /// never hears of the reader this way.
    pub fn missing_image_url_at(&self, x: f32, y: f32) -> Option<String> {
        self.missing_image_at(x, y, |node, state| {
            // The provider records either one only for an image it may load.
            if !matches!(state, Some(ResourceState::Limited | ResourceState::Failed)) {
                return None;
            }
            let source = node.data.attr(local_name!("src"))?.trim();
            url::Url::parse(source)
                .ok()
                .filter(|url| matches!(url.scheme(), "http" | "https"))
                .map(String::from)
        })
    }
    /// What `find` says of the missing image whose box is at a point.
    fn missing_image_at<T>(
        &self,
        x: f32,
        y: f32,
        find: impl Fn(&blitz_dom::Node, Option<ResourceState>) -> Option<T>,
    ) -> Option<T> {
        let (x, y) = (x / self.zoom, y / self.zoom);
        let mut found = None;
        self.missing_images(|node, state| {
            let pos = node.absolute_position(0.0, 0.0);
            let size = node.final_layout().size;
            if (pos.x..pos.x + size.width).contains(&x)
                && (pos.y..pos.y + size.height).contains(&y)
            {
                found = find(node, state);
            }
        });
        found
    }
    /// Where a link to `fragment` within the message scrolls to. Like a
    /// browser, it targets the first element with that id, or else the first
    /// `<a>` with that name, and opens the closed sections around it.
    pub fn fragment_y(&mut self, fragment: &str) -> Option<f32> {
        let email = self.email.as_mut()?;
        let value = url::Url::parse(&format!("https://email.invalid/{fragment}")).ok()?;
        let encoded = value.fragment()?;
        let fragment = percent_encoding::percent_decode_str(encoded)
            .decode_utf8()
            .ok()?;
        if fragment.is_empty() {
            return Some(0.0);
        }
        let (mut by_id, mut by_name) = (None, None);
        email.document.visit(|id, node| {
            if by_id.is_none() && node.data.attr(local_name!("id")) == Some(fragment.as_ref()) {
                by_id = Some(id);
            }
            if by_name.is_none()
                && node.data.is_element_with_tag_name(&local_name!("a"))
                && node.data.attr(local_name!("name")) == Some(fragment.as_ref())
            {
                by_name = Some(id);
            }
        });
        let target = by_id.or(by_name)?;
        if details::reveal(&mut email.document, target) {
            self.relayout_now();
        }
        let email = self.email.as_ref()?;
        Some(
            email
                .document
                .get_node(target)?
                .absolute_position(0.0, 0.0)
                .y
                * self.zoom,
        )
    }
}

/// The images of a message that don't show and that its reader would miss.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct MissingImageCounts {
    /// Loading went wrong, and may work another time.
    pub failed: i32,
    /// Over a limit of size or number, which no retry changes.
    pub limited: i32,
}

/// The smallest side of an image anyone looks at. Smaller ones are trackers
/// and spacers.
const SMALLEST_IMAGE: f32 = 4.0;

/// Whether the message itself asks for an image smaller than
/// [`SMALLEST_IMAGE`]. One that names no size isn't tiny, though it takes no
/// room until it loads, and neither is one whose box is larger all the same.
fn tiny(node: &blitz_dom::Node) -> bool {
    let Some(style) = node.primary_styles() else {
        return false;
    };
    let size = node.final_layout().size;
    if size.width >= SMALLEST_IMAGE && size.height >= SMALLEST_IMAGE {
        return false;
    }
    let position = style.get_position();
    let small = |length: &LengthPercentage| {
        let length = length.to_length();
        length.is_some_and(|length| length.px() < SMALLEST_IMAGE)
    };
    let capped = [&position.max_width, &position.max_height]
        .into_iter()
        .any(|size| matches!(size, MaxSize::LengthPercentage(length) if small(&length.0)));
    if capped {
        return true;
    }
    [
        (&position.width, local_name!("width")),
        (&position.height, local_name!("height")),
    ]
    .into_iter()
    .any(|(size, attribute)| match size {
        Size::LengthPercentage(length) => small(&length.0),
        Size::Auto => node
            .data
            .attr(attribute)
            .and_then(|value| value.trim().trim_end_matches("px").parse::<f32>().ok())
            .is_some_and(|length| length < SMALLEST_IMAGE),
        _ => false,
    })
}

/// The attachment an image shows, when it is one of the message's own: the
/// core names it.
fn attachment(node: &blitz_dom::Node) -> Option<i64> {
    node.data
        .attr(blitz_dom::LocalName::from(
            flectar_mail_core::mime::IMAGE_ATTACHMENT_ATTRIBUTE,
        ))?
        .parse()
        .ok()
}

/// What became of loading an image, or `None` if it was never asked for.
fn image_state(
    ledger: &HashMap<(usize, u64), ResourceState>,
    document: &HtmlDocument,
    node: &blitz_dom::Node,
) -> Option<ResourceState> {
    let source = node.data.attr(local_name!("src"))?;
    // The core draws the message's own images in, and leaves this of one over
    // its limits.
    if source == "cid:" && attachment(node).is_some() {
        return Some(ResourceState::Limited);
    }
    let state = |url: &str| ledger.get(&resource_key(document.id(), url)).copied();
    // The provider knows an address as the URL parser writes it.
    state(source).or_else(|| state(url::Url::parse(source.trim()).ok()?.as_str()))
}

impl GpuEmailRenderer {
    /// Calls `each` with every image that should show and doesn't, and with
    /// what became of loading it.
    fn missing_images(&self, mut each: impl FnMut(&blitz_dom::Node, Option<ResourceState>)) {
        let Some(email) = &self.email else {
            return;
        };
        let ledger = self
            .resources
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        email.document.visit(|id, node| {
            if node.data.is_element_with_tag_name(&local_name!("img"))
                && node
                    .element_data()
                    .is_some_and(|element| element.raster_image_data().is_none())
                && !email
                    .document
                    .node_chain(id)
                    .iter()
                    .any(|id| email.document.get_node(*id).is_some_and(excluded))
            {
                each(node, image_state(&ledger, &email.document, node));
            }
        });
    }

    pub fn missing_image_counts(&self) -> MissingImageCounts {
        let mut counts = MissingImageCounts::default();
        self.missing_images(|node, state| match state {
            Some(ResourceState::Loading | ResourceState::Blocked) => {}
            _ if tiny(node) => {}
            Some(ResourceState::Limited) => counts.limited += 1,
            _ => counts.failed += 1,
        });
        counts
    }

    pub fn image_placeholders(&self) -> Vec<crate::ReaderImage> {
        let mut items = Vec::new();
        self.missing_images(|node, state| {
            let pos = node.absolute_position(0.0, 0.0);
            let size = node.final_layout().size;
            if size.width < SMALLEST_IMAGE || size.height < SMALLEST_IMAGE {
                return;
            }
            let state = match state {
                Some(ResourceState::Loading) => "loading",
                Some(ResourceState::Blocked) => "blocked",
                Some(ResourceState::Limited) => "limited",
                _ => "failed",
            };
            items.push(crate::ReaderImage {
                x: pos.x * self.zoom,
                y: pos.y * self.zoom,
                width: size.width * self.zoom,
                height: size.height * self.zoom,
                alt: node.data.attr(local_name!("alt")).unwrap_or("").into(),
                state: state.into(),
            });
        });
        items
    }
}

/// The only markup emitted to the clipboard. Use computed directions,
/// including resolved auto direction, even for partial copies.
#[derive(Clone)]
enum CopyTag {
    /// A list that counts from a number, or one with bullets.
    List(Option<i64>),
    Item,
    Quote,
    /// A paragraph or heading, and whether it reads from the right.
    Paragraph(String, bool),
    Isolate(bool),
    Link(String),
    Mark(&'static str),
}

impl CopyTag {
    fn open(&self, out: &mut String) {
        match self {
            Self::List(None) => out.push_str("<ul>"),
            Self::List(Some(1)) => out.push_str("<ol>"),
            Self::List(Some(first)) => out.push_str(&format!(r#"<ol start="{first}">"#)),
            Self::Item => out.push_str("<li>"),
            Self::Quote => out.push_str("<blockquote>"),
            Self::Paragraph(name, rtl) => out.push_str(&format!(
                r#"<{name} dir="{}" style="white-space:pre-wrap">"#,
                if *rtl { "rtl" } else { "ltr" }
            )),
            Self::Isolate(true) => out.push_str(r#"<bdi dir="rtl">"#),
            Self::Isolate(false) => out.push_str(r#"<bdi dir="ltr">"#),
            Self::Link(url) => {
                out.push_str(r#"<a href=""#);
                append_escaped(out, url);
                out.push_str(r#"">"#);
            }
            Self::Mark(name) => out.push_str(&format!("<{name}>")),
        }
    }

    fn close(&self, out: &mut String) {
        let name = match self {
            Self::List(None) => "ul",
            Self::List(Some(_)) => "ol",
            Self::Item => "li",
            Self::Quote => "blockquote",
            Self::Paragraph(name, _) => name,
            Self::Isolate(_) => "bdi",
            Self::Link(_) => "a",
            Self::Mark(name) => name,
        };
        out.push_str(&format!("</{name}>"));
    }
}

/// The lists and quotes a paragraph is in, from the outermost.
fn copy_blocks(document: &HtmlDocument, root: NodeId) -> Vec<(NodeId, CopyTag)> {
    let mut blocks = Vec::new();
    let mut lists = Vec::new();
    for id in document.node_chain(root).into_iter().rev() {
        let Some(element) = document.get_node(id).and_then(|node| node.element_data()) else {
            continue;
        };
        match element.name.local.as_str() {
            "ul" => lists.push((id, CopyTag::List(None))),
            "ol" => lists.push((id, CopyTag::List(Some(1)))),
            "li" => {
                // Without a bullet or number it is a list in name only, such
                // as a row of links.
                let Some(item) = &element.list_item_data else {
                    lists.pop();
                    continue;
                };
                let Some((_, CopyTag::List(first))) = lists.last_mut() else {
                    continue;
                };
                // The numbers stay when the first items aren't copied.
                if let (Some(first), Marker::String(number)) = (first, &item.marker) {
                    *first = number.trim_end_matches(". ").parse().unwrap_or(1);
                }
                blocks.append(&mut lists);
                blocks.push((id, CopyTag::Item));
            }
            "blockquote" => blocks.push((id, CopyTag::Quote)),
            _ => {}
        }
    }
    blocks
}

/// What encloses each copied paragraph, from the outermost to the paragraph
/// itself. As in web engines, what holds the whole copy stays behind, but for
/// a list when several of its items or all of one are copied. Part of an item
/// or a heading is only words.
fn copied_blocks(
    document: &HtmlDocument,
    copied: &[(NodeId, usize, usize)],
) -> Vec<Vec<(NodeId, CopyTag)>> {
    // Spaces don't count, as a selection by words leaves out the last one.
    let letters = |root, range: Option<Range<usize>>| {
        text::inline(document, root)
            .and_then(|inline| inline.document_text(range.unwrap_or(0..inline.text.len())))
            .map_or(0, |text| {
                text.chars().filter(|c| !c.is_whitespace()).count()
            })
    };
    let copied_letters: usize = copied
        .iter()
        .map(|&(root, start, end)| letters(root, Some(start..end)))
        .sum();
    let mut blocks: Vec<_> = copied
        .iter()
        .map(|&(root, ..)| copy_blocks(document, root))
        .collect();
    let first = blocks.first().cloned().unwrap_or_default();
    let mut around = blocks
        .iter()
        .map(|blocks| {
            first
                .iter()
                .zip(blocks)
                .take_while(|(a, b)| a.0 == b.0)
                .count()
        })
        .min()
        .unwrap_or(0);
    if let Some((item, CopyTag::Item)) = first[..around].last() {
        let in_item: usize = details::inline_roots(document)
            .into_iter()
            .filter(|&root| document.node_chain(root).contains(item))
            .map(|root| letters(root, None))
            .sum();
        if copied_letters == in_item {
            around -= 1;
        }
    }
    if let Some((_, CopyTag::List(_))) = first[..around].last() {
        around -= 1;
    }
    for (blocks, &(root, ..)) in blocks.iter_mut().zip(copied) {
        blocks.drain(..around);
        let heading = document
            .node_chain(root)
            .into_iter()
            .filter_map(|id| document.get_node(id)?.element_data())
            .map(|element| element.name.local.as_str())
            .find(|name| matches!(*name, "h1" | "h2" | "h3" | "h4" | "h5" | "h6"))
            .filter(|_| copied.len() > 1 || copied_letters == letters(root, None));
        let rtl = text::inline(document, root).is_some_and(|inline| inline.layout.is_rtl());
        blocks.push((
            root,
            CopyTag::Paragraph(heading.unwrap_or("p").to_owned(), rtl),
        ));
    }
    blocks
}

fn copy_tags(document: &HtmlDocument, root: NodeId, source: NodeId) -> Vec<(NodeId, CopyTag)> {
    let mut tags = Vec::new();
    for id in document.node_chain(source).into_iter().rev() {
        let Some(node) = document.get_node(id) else {
            continue;
        };
        let Some(element) = node.element_data() else {
            continue;
        };
        if id != root
            && node.primary_styles().is_some_and(|style| {
                style.clone_display().outside()
                    == style::values::specified::box_::DisplayOutside::Inline
                    && style.clone_unicode_bidi() != UnicodeBidi::Normal
            })
        {
            tags.push((id, CopyTag::Isolate(reads_rtl(node))));
        }
        match element.name.local.as_str() {
            "a" => {
                if let Some(url) = node.data.attr(local_name!("href")).and_then(browser_url) {
                    tags.push((id, CopyTag::Link(url)));
                }
            }
            "b" | "strong" => tags.push((id, CopyTag::Mark("strong"))),
            "i" | "em" => tags.push((id, CopyTag::Mark("em"))),
            "u" | "ins" => tags.push((id, CopyTag::Mark("u"))),
            "s" | "strike" | "del" => tags.push((id, CopyTag::Mark("s"))),
            "code" | "kbd" | "samp" | "tt" => tags.push((id, CopyTag::Mark("code"))),
            _ => {}
        }
    }
    tags
}

impl GpuEmailRenderer {
    /// Build a small passive clipboard fragment in logical text order. Never
    /// copy email CSS, event attributes, or remote image references.
    pub fn selected_html(&self) -> String {
        let Some(email) = &self.email else {
            return String::new();
        };
        let doc = &email.document;
        let copied = doc.get_text_selection_ranges();
        let blocks = copied_blocks(doc, &copied);
        let mut html = String::new();
        let mut open: Vec<(NodeId, CopyTag)> = Vec::new();
        for ((root, start, end), blocks) in copied.into_iter().zip(blocks) {
            let Some(inline) = text::inline(doc, root) else {
                continue;
            };
            for (range, source) in text::spans(inline, start..end) {
                if !doc.get_node(source).is_some_and(visible) {
                    continue;
                }
                let Some(content) = inline.document_text(range).filter(|s| !s.is_empty()) else {
                    continue;
                };
                // A direction boundary or a link can enclose several styles,
                // and a list several paragraphs. Keep its scope intact across
                // those changes.
                let mut tags = blocks.clone();
                tags.extend(copy_tags(doc, root, source));
                let common = open
                    .iter()
                    .zip(&tags)
                    .take_while(|(a, b)| a.0 == b.0)
                    .count();
                for (_, tag) in open[common..].iter().rev() {
                    tag.close(&mut html);
                }
                for (_, tag) in &tags[common..] {
                    tag.open(&mut html);
                }
                open = tags;
                append_escaped(&mut html, &content);
            }
        }
        for (_, tag) in open.iter().rev() {
            tag.close(&mut html);
        }
        html
    }
}
