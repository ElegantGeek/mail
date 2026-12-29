//! MCP over Streamable HTTP on Android, served in the app process by the
//! EGM SDK (`egm-core`). The tool dispatch, permissions, rate limits and
//! activity log are the same as the desktop bridge's and the OpenHarmony
//! endpoint's: every call still goes through `server::answer`.

use std::io;
use std::sync::{Arc, Mutex};

use egm_core::{
    CallToolResult, ContentBlock, EgmServerBuilder, RunningServer, ToolFuture, ToolHandler,
    ToolRegistration,
};
use flectar_mail_core::Core;
use serde_json::Value;
use tokio::runtime::Handle;

use super::protocol::{self, Request};
use super::server::{self, RateLimiter};
use super::tools;

/// How the Settings page sees the server this app runs.
#[derive(Clone)]
pub(super) enum Setup {
    /// Agent access is off, so no server runs.
    Closed,
    /// The server could not start while access is on.
    Failed,
    /// The text to paste in an MCP app: endpoint, port and bearer token.
    Open(String),
}

static STATE: Mutex<State> = Mutex::new(State::Closed);

enum State {
    Closed,
    Failed,
    Open(String),
}

/// The current setup, for Settings → AI agents.
pub(super) fn setup() -> Setup {
    match STATE.lock() {
        Ok(state) => match &*state {
            State::Closed => Setup::Closed,
            State::Failed => Setup::Failed,
            State::Open(text) => Setup::Open(text.clone()),
        },
        Err(_) => Setup::Failed,
    }
}

/// The EGM client prompt for a running server: fixed header, the endpoint,
/// one `端口：<port>` line, and the Authorization header. Only the concrete
/// addresses the server bound appear.
fn client_prompt(status: &Value, token: &str) -> String {
    let port = status["port"].as_u64().unwrap_or(0);
    let path = status["path"].as_str().unwrap_or("/mcp");
    let urls: Vec<String> = status["addrs"]
        .as_array()
        .map(|addrs| {
            addrs
                .iter()
                .filter_map(|addr| addr.as_str())
                .map(|addr| format!("http://{addr}{path}"))
                .collect()
        })
        .unwrap_or_default();
    let mut text = String::from("请帮我配置这个 MCP 服务（Streamable HTTP）：\n");
    if urls.len() == 1 {
        text.push_str(&format!("端点：{}\n", urls[0]));
    } else {
        text.push_str("端点：\n");
        for url in &urls {
            text.push_str(url);
            text.push('\n');
        }
    }
    text.push_str(&format!("端口：{port}\n"));
    text.push_str(&format!("Authorization: Bearer {token}"));
    text
}

/// The running EGM server. Dropping it closes the listeners.
pub(super) struct EgmAgentServer {
    _running: RunningServer,
}

impl EgmAgentServer {
    /// Starts the Streamable HTTP server on loopback: the app on this device
    /// is the MCP app this build serves. Port 0 lets the system pick a free
    /// port; the EGM SDK generates the bearer token and enforces it.
    pub(super) fn start(runtime: &Handle, core: Arc<Core>) -> io::Result<Self> {
        let limiter = Arc::new(Mutex::new(RateLimiter::default()));
        let mut builder = EgmServerBuilder::new(
            "flectar-mail",
            env!("CARGO_PKG_VERSION"),
            tools::INSTRUCTIONS,
        )
        .bind_addresses(["127.0.0.1"]);

        for tool in tools::TOOLS.iter().filter_map(tools::for_sandboxed_apps) {
            let name = tool.name.to_owned();
            let tool_name = name.clone();
            let core_for = Arc::clone(&core);
            let limiter_for = Arc::clone(&limiter);
            let handler: ToolHandler = Arc::new(move |args: Value| -> ToolFuture {
                let core = Arc::clone(&core_for);
                let limiter = Arc::clone(&limiter_for);
                let tool_name = tool_name.clone();
                Box::pin(async move {
                    let arguments = match args {
                        Value::Object(map) => map,
                        _ => serde_json::Map::new(),
                    };
                    let request = Request {
                        protocol: protocol::PROTOCOL,
                        version: env!("CARGO_PKG_VERSION").to_owned(),
                        agent: "EGM MCP".to_owned(),
                        tool: tool_name,
                        arguments,
                    };
                    let response = server::answer(&core, &limiter, request).await;
                    let mut result = if response.is_error {
                        CallToolResult::error(vec![ContentBlock::text(response.text)])
                    } else {
                        CallToolResult::success(vec![ContentBlock::text(response.text)])
                    };
                    result.structured_content = response.structured;
                    Ok(result)
                })
            });
            let registration = ToolRegistration {
                name: name.clone(),
                title: Some(tool.title.to_owned()),
                description: tool.description.to_owned(),
                input_schema: (tool.input_schema)(),
                output_schema: None,
                annotations: None,
                handler,
            };
            if let Err(error) = builder.register_tool(registration) {
                tracing::warn!(%error, "could not register MCP tool {name}");
            }
        }

        let server = builder.build();
        let running = match runtime.block_on(server.start_http()) {
            Ok(running) => running,
            Err(error) => {
                if let Ok(mut state) = STATE.lock() {
                    *state = State::Failed;
                }
                return Err(io::Error::other(error.to_string()));
            }
        };
        let text = client_prompt(&running.status_json(), running.token());
        if let Ok(mut state) = STATE.lock() {
            *state = State::Open(text);
        }
        Ok(Self { _running: running })
    }
}

impl Drop for EgmAgentServer {
    fn drop(&mut self) {
        if let Ok(mut state) = STATE.lock() {
            *state = State::Closed;
        }
    }
}
