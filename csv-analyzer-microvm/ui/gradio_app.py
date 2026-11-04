import os

import gradio as gr
from session import MicrovmSession

MAX_CSV_BYTES = 50 * 1024 * 1024


def _terminate(session: MicrovmSession | None) -> None:
    if session is not None:
        try:
            session.terminate()
        except Exception:
            pass


def end_session(session: MicrovmSession | None):
    _terminate(session)
    return None, [], "No active session. Upload a CSV to start."


def start_session(file_path: str | None, session: MicrovmSession | None):
    _terminate(session)
    if not file_path:
        return None, [], "No active session. Upload a CSV to start."
    if not file_path.lower().endswith(".csv"):
        return None, [], "Error: only .csv files are supported."
    if os.path.getsize(file_path) > MAX_CSV_BYTES:
        return None, [], "Error: file exceeds 50 MB."

    new_session = None
    try:
        new_session = MicrovmSession()
        new_session.start()
        with open(file_path, "rb") as f:
            response = new_session.request(
                "POST",
                "/upload",
                files={"file": (os.path.basename(file_path), f, "text/csv")},
            )
        if not response.ok:
            detail = response.json().get("detail", response.text)
            _terminate(new_session)
            return None, [], f"Error: {detail}"
        info = response.json()
        return (
            new_session,
            [],
            f"Loaded {info['rows']:,} rows x {info['columns']} columns in MicroVM `{new_session.microvm_id}`.",
        )
    except Exception as e:
        _terminate(new_session)
        return None, [], f"Error: {e}"


def format_runs(runs: list[dict]) -> str:
    if not runs:
        return ""
    parts = []
    for i, run in enumerate(runs, 1):
        parts.append(
            f"<details><summary>Step {i}{'' if run['ok'] else ' (error)'}</summary>\n\n"
            f"```python\n{run['code']}\n```\n```\n{run['output']}\n```\n</details>"
        )
    return "\n\n" + "\n".join(parts)


def chat(message: str, history: list[dict], session: MicrovmSession | None):
    history = history or []
    if not message.strip():
        return history, "", session
    if session is None or session.microvm_id is None:
        history = history + [
            {"role": "assistant", "content": "Upload a CSV first."},
        ]
        return history, "", session

    history = history + [{"role": "user", "content": message}]
    try:
        response = session.request("POST", "/chat", json={"question": message})
        if response.ok:
            body = response.json()
            answer = body["answer"] + format_runs(body["code_runs"])
        else:
            answer = f"Error: {response.json().get('detail', response.text)}"
    except Exception as e:
        answer = f"Error: {e}"
    history.append({"role": "assistant", "content": answer})
    return history, "", session


def create_interface():
    with gr.Blocks(title="CSV Analyzer") as demo:
        gr.HTML(
            """
            <div style="text-align:center">
              <h1>CSV Analyzer</h1>
              <p>Upload a CSV and chat about it. Each session runs in its own
              isolated AWS Lambda MicroVM; Amazon Nova Pro runs pandas code for exact answers.</p>
            </div>
            """
        )
        session_state = gr.State(None, delete_callback=_terminate)

        with gr.Row():
            with gr.Column(scale=1):
                file_input = gr.File(
                    label="CSV file (max 50 MB)", file_types=[".csv"], type="filepath"
                )
                status = gr.Markdown("No active session. Upload a CSV to start.")
                gr.Markdown("Do not upload sensitive or personal data.")
                end_btn = gr.Button("End session", variant="secondary")
            with gr.Column(scale=2):
                chatbot = gr.Chatbot(label="Analysis", height=500)
                question = gr.Textbox(
                    label="Question",
                    placeholder="e.g., What is the average value per category?",
                    max_length=2000,
                )
                send_btn = gr.Button("Ask", variant="primary")

        file_input.change(
            start_session,
            inputs=[file_input, session_state],
            outputs=[session_state, chatbot, status],
            show_progress="full",
        )
        end_btn.click(
            end_session,
            inputs=session_state,
            outputs=[session_state, chatbot, status],
        ).then(lambda: None, outputs=file_input)
        for trigger in (send_btn.click, question.submit):
            trigger(
                chat,
                inputs=[question, chatbot, session_state],
                outputs=[chatbot, question, session_state],
            )
    return demo


def main():
    create_interface().queue().launch(server_name="127.0.0.1", server_port=7860, show_error=True)


if __name__ == "__main__":
    main()
