# Blood 0.0.26 Verified API Cheatsheet (PyME-RAG)

`package.blood` and `package.lock` are ALREADY configured with `pdf`, `http`, `ui`, `ui.app`, and `ui.tokens`. Start writing code right away — no need to grep `~/.cache/blood` or `std.sig`!

## 1. Reading PDFs from `./docs/` with `pkg/pdf`
```blood
fn read_pdf_text(path: str) -> str needs { std.sys.Fs } fails { std.sys.IoError, pdf.Error, std.Malformed } {
    let bytes = std.sys.Fs.read_regular_bounded(path, 4 * 1024 * 1024)?
    let data: [u8] = bytes.view_of()
    let doc = pdf.parse_doc(data)?
    let pages = pdf.collect_pages(data, mut doc)?
    let out = std.bytes.Bytes.new()
    pdf.extract_all_text(data, mut doc, pages, mut out)?
    std.text.from_utf8_slice(out.view_of())?
}
```
Note: `std.sys.Fs.read_regular_bounded` reads bytes; `out.view_of()` gives `[u8]`.

## 2. Calling HTTP JSON APIs with `pkg/http` + `@derive(std.Json)`
```blood
@derive(std.Json)
pub struct EmbedReq { model: str, input: Vec<str>, dimensions: u64 }

@derive(std.Json)
pub struct EmbedItem { index: u64, embedding: Vec<f32> }

@derive(std.Json)
pub struct EmbedRes { data: Vec<EmbedItem> }

pub fn fetch_embeddings(texts: Vec<str>) -> EmbedRes needs { http.Client } fails { http.ClientError } {
    let req = http.ClientRequest.post("http://127.0.0.1:8081/v1/embeddings")
        .with_json(EmbedReq { model: "tencent/WeMM-Embedding-Omni-0.9B", input: texts, dimensions: 256 })
        .with_timeout(http.ClientTimeout { total_ms: 60_000 })
    http.Client.execute(req)?.filter_status_ok()?.json<EmbedRes>()?
}
```
For Strata Chat (`http://127.0.0.1:8080/v1/chat/completions`):
```blood
@derive(std.Json)
pub struct ChatMsg { role: str, content: str }

@derive(std.Json)
pub struct ChatReq { model: str, messages: Vec<ChatMsg>, temperature: f32, max_tokens: u64, stream: bool }

@derive(std.Json)
pub struct ChatChoiceMsg { content: str }

@derive(std.Json)
pub struct ChatChoice { message: ChatChoiceMsg }

@derive(std.Json)
pub struct ChatRes { choices: Vec<ChatChoice> }

pub fn fetch_chat(system_prompt: str, user_prompt: str) -> str needs { http.Client } fails { http.ClientError, http.InvalidHeader } {
    let msgs: Vec<ChatMsg> = [
        ChatMsg { role: "system", content: system_prompt },
        ChatMsg { role: "user", content: user_prompt },
    ]
    let req = http.ClientRequest.post("http://127.0.0.1:8080/v1/chat/completions")
        .with_bearer("strata-local")?
        .with_json(ChatReq { model: "strata", messages: msgs, temperature: 0.2, max_tokens: 512, stream: false })
        .with_timeout(http.ClientTimeout { total_ms: 90_000 })
    let res = http.Client.execute(req)?.filter_status_ok()?.json<ChatRes>()?
    if res.choices.len() > 0 { res.choices[0].message.content.clone() } else { "" }
}
```
- In `main()`: `provide { http.Client.Host, ui.WindowHost } { ... }` provides `http.Client`, `std.sys.Fs`, `std.sys.Stdio`, `std.os`, and `ui.WindowHost` all at once!
- In `test "..."`: `provide { http.Client.Stub(.empty()) } { http.ClientStubCtrl.on_post("/v1/embeddings", 200, r#"..."#); ... }` tests HTTP without network!
- `std.json.encode(x)` and `std.json.decode<T>(s)?` work on any `@derive(std.Json)` struct.

## 3. Native GUI with `pkg/ui` + `pkg/ui/app` + `ui.kit`
```blood
// In main(), use an inline closure for `on` so it can call `needs { http.Client, std.sys.Fs }` functions:
provide { http.Client.Host, ui.WindowHost } {
    ui.app.run("PyME-RAG — Suministros del Norte", 980.0, 700.0, state, draw, |mut s, move msg, mut _cmds| {
        handle_msg(mut s, move msg)
    })
}
```
Key widgets & styles:
- Theme/palette: `let th = ui.tokens.Theme.Dark` and `let pal = ui.Theme.dark()` (`pal.text`, `pal.muted`, `pal.subtle`)
- Text style: `let st = v.style(ui.Style.plain().with_font(ui.Font.sized(13.0, 0)).with_color(pal.text))`
- Layout:
  * Root: `v.col("root", ui.Box { w: .Fill, h: .Fill, pad: ui.Insets.all(16.0), gap: 10.0 }) { mut v => ... }`
  * Row: `v.row("key", ui.Box { w: .Fill, h: .Hug, align: .Center, gap: 8.0 }) { mut v => ... }`
  * Scrollable area: `v.scroll("results", ui.Box { w: .Fill, h: .Fill, gap: 8.0 }) { mut v => ... }`
- Widgets:
  * `v.text("key", label, st)`
  * `v.field("key", "Placeholder...", s.query.clone(), ui.FieldSpec { w: .Fill, h: .Fixed { pt: 34.0 } }, |move text| Msg.SetQuery(text))`
  * `ui.kit.button(mut v, "key", "Buscar", ui.kit.ButtonStyle { kind: .Primary, size: .Md }, th, Msg.Search)` (kinds: `.Primary`, `.Secondary`, `.Ghost`, `.Danger`; sizes: `.Sm`, `.Md`)
  * `ui.kit.badge(mut v, "key", "RRHH", .Ok, th)` (tones: `.Neutral`, `.Accent`, `.Ok`, `.Warn`, `.Danger`)
  * `ui.kit.tabs(mut v, "tabs", ["Todas", "RRHH", "Catálogo", "Facturación", "Soporte TI"], s.tab, ui.kit.TabVariant.Pill, th, |i| Msg.SetTab(i))`
  * `ui.kit.card(mut v, "card_key", 12.0, 10.0, 8.0, th) { mut v => ... }`
  * `ui.kit.section_heading(mut v, "sec_key", "Título", th)`

## 4. Everyday Blood 0.0.26 Syntax Reminders
- Mutable locals: `let i: u64 = 0` then `i += 1` (NEVER `let mut`).
- `s.len()`, `v.len()`, `s.trim()`, `s.is_empty()`, `s.contains(sub)`, `s.lines()`, `s.split(sep)`, `s.push(other)`, `s.clone()`.
- String interpolation: `"Total: $n ($score)"` or `"${a + b}"`.
- Numeric conversion: `x.to_f32()`, `x.to_u64()` (NEVER `as`).
- CLI args: `let args = std.os.args()` (`args[0]` is first user arg, NOT program name!).
- Print to stdout: `std.sys.Stdio.write_out(text)?`
- `std.f32.sqrt(x)` for `f32`, `std.f64.sqrt(x)` for `f64`.
- Lowercase strings: `std.text.lower(s)` or `std.text.ascii_lower_str(s)` (both return owned `str`).
- Project layout is FLAT at package root: put `rag.blood`, `rag_tests.blood`, and `main.blood` directly in `.` (no `src/` folder).
