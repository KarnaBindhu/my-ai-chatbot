import os
import json
import re
import sqlite3
import uuid
import shutil
import secrets
import time
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import types
from streamlit_mic_recorder import mic_recorder

import streamlit_mic_recorder



def install_mic_recorder_icon_css():
    """Install a cache-safe outline microphone icon."""
    package_dir = Path(streamlit_mic_recorder.__file__).parent
    build_dir = package_dir / "frontend" / "build"
    css_dir = build_dir / "static" / "css"
    html_path = build_dir / "index.html"

    if not html_path.exists():
        raise FileNotFoundError("Microphone component HTML not found.")

    html = html_path.read_text(encoding="utf-8")

    match = re.search(
        r"""href=["'](?:\./)?static/css/(main[^"']+\.css)["']""",
        html
    )

    if not match:
        raise RuntimeError("Could not locate microphone component CSS link.")

    original_css = css_dir / match.group(1)
    if not original_css.exists():
        raise FileNotFoundError("Original microphone CSS not found.")

    target_css = css_dir / "main.chatbot-outline-mic.css"
    css = original_css.read_text(encoding="utf-8")

    marker = "AI_CHATBOT_OUTLINE_MIC_V3"

    if marker not in css:
        icon_css = r"""
/* AI_CHATBOT_OUTLINE_MIC_V3 */

.myButton {
    position: relative !important;
    width: 42px !important;
    min-width: 42px !important;
    height: 42px !important;
    padding: 0 !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    border-radius: 50% !important;
    font-size: 0 !important;
    line-height: 0 !important;
    overflow: hidden !important;
}

.myButton::before {
    content: "";
    display: block !important;
    width: 22px !important;
    height: 22px !important;
    flex: 0 0 22px !important;
    background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23202123' stroke-width='1.7' stroke-linecap='round' stroke-linejoin='round'%3E%3Crect x='9' y='2.5' width='6' height='12' rx='3'/%3E%3Cpath d='M5.5 10.5v1.5a6.5 6.5 0 0 0 13 0v-1.5M12 18.5v3M9 21.5h6'/%3E%3C/svg%3E") !important;
    background-repeat: no-repeat !important;
    background-position: center !important;
    background-size: contain !important;
}
"""
        css += "\n" + icon_css

    target_css.write_text(css, encoding="utf-8")

    new_html = re.sub(
        r"""href=["'](?:\./)?static/css/main[^"']+\.css["']""",
        f'href="./static/css/{target_css.name}"',
        html,
        count=1
    )

    if new_html == html and target_css.name not in html:
        raise RuntimeError("Could not update microphone stylesheet reference.")

    html_path.write_text(new_html, encoding="utf-8")

    print("SUCCESS: New microphone stylesheet installed.")
    print("Stylesheet:", target_css.name)


install_mic_recorder_icon_css()



# =====================================
# 1. CONFIGURATION
# =====================================

load_dotenv()
os.environ.setdefault("GOOGLE_GENAI_HTTP_CLIENT", "httpx")

st.set_page_config(
    page_title="My AI Chatbot",
    page_icon="🤖",
    layout="wide"
)

MODEL_NAME = "gemini-3.5-flash-lite"
API_KEY = os.getenv("GEMINI_API_KEY")

if not API_KEY:
    try:
        API_KEY = st.secrets["GEMINI_API_KEY"]
    except Exception:
        API_KEY = None

BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "chat_history.db"
UPLOAD_DIR = BASE_DIR / "uploads"

MAX_UPLOAD_MB = 20

if "dark_mode" not in st.session_state:
    st.session_state.dark_mode = False


# =====================================
# 2. CSS
# =====================================

st.markdown("""
<style>
.stApp {
    background: #ffffff;
    color: #202123;
}

.block-container {
    max-width: 900px;
    padding-top: 2rem;
    padding-bottom: 6rem;
}

[data-testid="stSidebar"] {
    background-color: #f9f9f9;
    border-right: 1px solid #eeeeee;
}

.main-heading {
    font-size: 32px;
    font-weight: 650;
    text-align: center;
    color: #202123;
    margin-top: 90px;
}

.main-subheading {
    text-align: center;
    color: #777777;
    margin-bottom: 35px;
}

.suggestion-card {
    border: 1px solid #e5e5e5;
    border-radius: 13px;
    padding: 17px;
    min-height: 100px;
    margin-bottom: 10px;
    background: white;
}

.suggestion-card strong {
    color: #202123;
}

.suggestion-card p {
    color: #777777;
    font-size: 13px;
}

[data-testid="stChatMessage"] {
    background: transparent;
    border: none;
}

[data-testid="stChatInput"] {
    border-radius: 18px;
    background: white;
    border: 1px solid #dddddd;
}






/* Minimal circular plus-only file uploader */

[data-testid="stFileUploader"] {
    width: 42px !important;
    min-width: 42px !important;
    max-width: 42px !important;
}

[data-testid="stFileUploaderDropzone"] {
    width: 42px !important;
    height: 42px !important;
    min-height: 42px !important;
    padding: 0 !important;
    margin: 0 !important;
    border: none !important;
    background: transparent !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
}

[data-testid="stFileUploaderDropzoneInstructions"] {
    display: none !important;
}

/* Target the actual Streamlit uploader button */
[data-testid="stFileUploader"] [data-testid="stBaseButton-secondary"],
[data-testid="stFileUploader"] [data-testid="baseButton-secondary"],
[data-testid="stFileUploaderDropzone"] button {
    width: 40px !important;
    min-width: 40px !important;
    height: 40px !important;
    padding: 0 !important;
    margin: 0 !important;
    border: none !important;
    border-radius: 50% !important;
    background: #eeeeee !important;
    position: relative !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    text-indent: -9999px !important;
    line-height: 0 !important;
    overflow: hidden !important;
}

/* Hide the original button contents */
[data-testid="stFileUploader"] [data-testid="stBaseButton-secondary"] > *,
[data-testid="stFileUploader"] [data-testid="baseButton-secondary"] > *,
[data-testid="stFileUploaderDropzone"] button > * {
    visibility: hidden !important;
}

/* Display only the plus symbol */
[data-testid="stFileUploader"] [data-testid="stBaseButton-secondary"]::after,
[data-testid="stFileUploader"] [data-testid="baseButton-secondary"]::after,
[data-testid="stFileUploaderDropzone"] button::after {
    content: "+" !important;
    position: absolute !important;
    inset: 0 !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    text-indent: 0 !important;
    font-size: 27px !important;
    font-weight: 400 !important;
    line-height: 1 !important;
    color: #222222 !important;
    visibility: visible !important;
    pointer-events: none !important;
}

</style>
""", unsafe_allow_html=True)


# =====================================
# 3. DATABASE
# =====================================

def initialize_database():

    with sqlite3.connect(DB_PATH) as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (conversation_id)
                    REFERENCES conversations(id)
                    ON DELETE CASCADE
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS attachments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                message_id INTEGER NOT NULL,
                filename TEXT NOT NULL,
                mime_type TEXT NOT NULL,
                file_path TEXT NOT NULL,
                FOREIGN KEY (message_id)
                    REFERENCES messages(id)
                    ON DELETE CASCADE
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS shared_conversations (
                token TEXT PRIMARY KEY,
                conversation_id INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS message_feedback (
                message_id INTEGER PRIMARY KEY,
                rating INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)


def create_conversation(title):

    with sqlite3.connect(DB_PATH) as conn:

        cursor = conn.execute(
            "INSERT INTO conversations (title) VALUES (?)",
            (title[:50],)
        )

        return cursor.lastrowid


def save_message(conversation_id, role, content):

    with sqlite3.connect(DB_PATH) as conn:

        cursor = conn.execute(
            """
            INSERT INTO messages (conversation_id, role, content)
            VALUES (?, ?, ?)
            """,
            (conversation_id, role, content)
        )

        return cursor.lastrowid


def save_feedback(message_id, rating):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO message_feedback (message_id, rating)
            VALUES (?, ?)
            ON CONFLICT(message_id)
            DO UPDATE SET rating = excluded.rating,
                          created_at = CURRENT_TIMESTAMP
            """,
            (message_id, rating)
        )


def save_attachment(message_id, conversation_id, uploaded_file):

    folder = UPLOAD_DIR / str(conversation_id)
    folder.mkdir(parents=True, exist_ok=True)

    extension = Path(uploaded_file.name).suffix.lower()
    unique_name = f"{uuid.uuid4().hex}{extension}"

    file_path = folder / unique_name

    file_path.write_bytes(uploaded_file.getvalue())

    with sqlite3.connect(DB_PATH) as conn:

        conn.execute(
            """
            INSERT INTO attachments
            (message_id, filename, mime_type, file_path)
            VALUES (?, ?, ?, ?)
            """,
            (
                message_id,
                uploaded_file.name,
                uploaded_file.type,
                str(file_path)
            )
        )


def load_messages(conversation_id):

    with sqlite3.connect(DB_PATH) as conn:

        rows = conn.execute(
            """
            SELECT id, role, content
            FROM messages
            WHERE conversation_id = ?
            ORDER BY id
            """,
            (conversation_id,)
        ).fetchall()

        result = []

        for message_id, role, content in rows:

            attachments = conn.execute(
                """
                SELECT filename, mime_type, file_path
                FROM attachments
                WHERE message_id = ?
                """,
                (message_id,)
            ).fetchall()

            result.append({
                "id": message_id,
                "role": role,
                "content": content,
                "attachments": [
                    {
                        "filename": a[0],
                        "mime_type": a[1],
                        "file_path": a[2]
                    }
                    for a in attachments
                ]
            })

        return result


def get_conversations():

    with sqlite3.connect(DB_PATH) as conn:

        return conn.execute(
            """
            SELECT id, title
            FROM conversations
            ORDER BY id DESC
            """
        ).fetchall()





def search_conversations(query):
    query = query.strip().lower()

    if not query:
        return []

    with sqlite3.connect(DB_PATH) as conn:
        return conn.execute(
            """
            SELECT DISTINCT c.id, c.title
            FROM conversations c
            LEFT JOIN messages m
                ON c.id = m.conversation_id AND m.role = 'user'
            WHERE LOWER(c.title) LIKE ?
               OR LOWER(m.content) LIKE ?
            ORDER BY c.id DESC
            """,
            (f"%{query}%", f"%{query}%")
        ).fetchall()


def rename_conversation(conversation_id, new_title):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "UPDATE conversations SET title = ? WHERE id = ?",
            (new_title[:50], conversation_id)
        )


def create_share_link(conversation_id):
    token = secrets.token_urlsafe(24)

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO shared_conversations (token, conversation_id)
            VALUES (?, ?)
            """,
            (token, conversation_id)
        )

    headers = st.context.headers
    host = headers.get("Host", "localhost:8501")
    scheme = headers.get("X-Forwarded-Proto", "http")

    return f"{scheme}://{host}/?share={token}"


def get_shared_conversation(token):
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            """
            SELECT conversation_id
            FROM shared_conversations
            WHERE token = ?
            """,
            (token,)
        ).fetchone()

    if not row:
        return None

    return load_messages(row[0])


def revoke_share_links(conversation_id):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "DELETE FROM shared_conversations WHERE conversation_id = ?",
            (conversation_id,)
        )


def delete_conversation(conversation_id):

    with sqlite3.connect(DB_PATH) as conn:

        conn.execute(
            "DELETE FROM attachments WHERE message_id IN "
            "(SELECT id FROM messages WHERE conversation_id = ?)",
            (conversation_id,)
        )

        conn.execute(
            "DELETE FROM messages WHERE conversation_id = ?",
            (conversation_id,)
        )

        conn.execute(
            "DELETE FROM conversations WHERE id = ?",
            (conversation_id,)
        )

    folder = UPLOAD_DIR / str(conversation_id)

    if folder.exists():
        shutil.rmtree(folder)


# =====================================
# 4. INITIALIZE SESSION
# =====================================

initialize_database()

if "messages" not in st.session_state:
    st.session_state.messages = []

if "current_conversation_id" not in st.session_state:
    st.session_state.current_conversation_id = None

if "upload_key" not in st.session_state:
    st.session_state.upload_key = 0


# =====================================
# 5. GEMINI CONNECTION
# =====================================

if not API_KEY:
    st.error("Gemini API key not found. Check your .env file.")
    st.stop()

client = genai.Client(api_key=API_KEY)


def generate_with_retry(history, prompt_mode="Professional"):
    """Retry temporary Gemini errors with exponential backoff."""

    delays = [2, 4, 8]

    for attempt in range(len(delays) + 1):
        try:
            stream = client.models.generate_content_stream(
                model=MODEL_NAME,
                contents=history,
                config=types.GenerateContentConfig(
                    system_instruction=(
                        "You are a friendly and knowledgeable AI tutor. "
                        "Analyze uploaded PDFs and images using their actual contents. "
                        "Answer follow-up questions using previous conversation context. "
                        "Never pretend to have read a file if unavailable. "
                        "\\n\\nSelected response mode: " + prompt_mode + ". "
                        + {
                            "Professional": (
                                "Use polished, precise and professional language. "
                                "Organize answers clearly with appropriate headings."
                            ),
                            "Coding": (
                                "Use a programming-focused teaching style. Explain "
                                "programming concepts from a developer's perspective. "
                                "For questions such as What is Python, explain Python "
                                "as a programming language and include a small relevant "
                                "Python code example. For coding tasks, provide working "
                                "code and explain its logic. Include complexity and "
                                "edge cases when relevant. Do not force code into "
                                "unrelated topics."
                            ),
                            "Detailed": (
                                "Give a comprehensive explanation. Include definitions, "
                                "background, how things work, step-by-step explanations, "
                                "examples, applications, and advantages or limitations "
                                "where relevant."
                            ),
                            "Simple": (
                                "Assume the user is a complete beginner. Use very easy "
                                "everyday English and short sentences. Start with a "
                                "direct answer. Use a familiar analogy when helpful. "
                                "Keep basic answers short, around 2 to 5 sentences. "
                                "Avoid technical jargon and code unless explicitly asked."
                            )
                        }.get(
                            prompt_mode,
                            "Use clear, friendly English and helpful examples."
                        )
                    ),
                    max_output_tokens=2048
                )
            )

            # Read the complete stream before displaying it.
            # This also allows retries if an error occurs during streaming.
            chunks = []

            for chunk in stream:
                if chunk.text:
                    chunks.append(chunk.text)

            return "".join(chunks)

        except Exception as e:
            error_text = str(e).upper()

            temporary_errors = (
                "503", "UNAVAILABLE", "429",
                "500", "502", "504", "RESOURCE_EXHAUSTED"
            )

            is_temporary = any(
                item in error_text for item in temporary_errors
            )

            if not is_temporary or attempt == len(delays):
                raise

            wait_time = delays[attempt]
            print(
                f"Temporary Gemini error. "
                f"Retrying in {wait_time} seconds..."
            )
            time.sleep(wait_time)



# =====================================
# PUBLIC SHARED CONVERSATION
# =====================================

share_token = st.query_params.get("share")

if share_token:
    shared_messages = get_shared_conversation(share_token)

    st.markdown("# 🤖 My AI Chatbot")
    st.caption("Shared conversation · Read-only")

    if shared_messages is None:
        st.error("This share link is invalid or no longer available.")
    else:
        for message in shared_messages:
            avatar = "👤" if message["role"] == "user" else "🤖"

            with st.chat_message(message["role"], avatar=avatar):
                st.markdown(message["content"])

        if message["role"] == "assistant":

                for attachment in message.get("attachments", []):
                    st.caption(f"📎 {attachment['filename']}")

    st.info("You are viewing a shared conversation. You cannot edit it.")
    st.stop()


# =====================================
# 6. SIDEBAR
# =====================================

st.sidebar.markdown("## 🤖 My AI Chatbot")

st.sidebar.toggle("🌙 Dark Mode", key="dark_mode")

if st.session_state.dark_mode:
    st.markdown("""
    <style>
    .stApp,
    [data-testid="stAppViewContainer"],
    [data-testid="stMain"],
    [data-testid="stMainBlockContainer"] {
        background-color: #212121 !important;
        color: #eeeeee !important;
    }

    [data-testid="stHeader"] {
        background-color: #212121 !important;
    }

    [data-testid="stSidebar"],
    [data-testid="stSidebar"] > div:first-child {
        background-color: #171717 !important;
        color: #eeeeee !important;
    }

    .stApp p,
    .stApp label,
    .stApp h1,
    .stApp h2,
    .stApp h3,
    .stApp li,
    .stApp span,
    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] label {
        color: #eeeeee;
    }

    .main-heading {
        color: #ffffff !important;
    }

    .main-subheading {
        color: #bbbbbb !important;
    }

    .suggestion-card {
        background-color: #2b2b2b !important;
        border-color: #444444 !important;
    }

    .suggestion-card strong {
        color: #ffffff !important;
    }

    .suggestion-card p {
        color: #cccccc !important;
    }

    [data-testid="stChatMessage"] {
        background: transparent !important;
    }

    [data-testid="stVerticalBlockBorderWrapper"] {
        background-color: #292929 !important;
        border-color: #444444 !important;
    }

    input,
    textarea,
    [data-baseweb="input"] > div,
    [data-baseweb="select"] > div {
        background-color: #303030 !important;
        color: #ffffff !important;
        border-color: #555555 !important;
    }

    input::placeholder,
    textarea::placeholder {
        color: #aaaaaa !important;
    }

    [data-testid="stButton"] button,
    [data-testid="stPopover"] button {
        background-color: #343434;
        color: #ffffff !important;
        border-color: #555555;
    }

    [data-testid="stFileUploaderDropzone"] {
        background-color: #303030 !important;
        border-color: #555555 !important;
    }

    [data-testid="stFileUploaderDropzone"] button {
        background-color: #444444 !important;
    }

    [data-testid="stFileUploaderDropzone"] button::after {
        color: #ffffff !important;
    }

    [data-baseweb="popover"],
    [data-baseweb="menu"],
    [role="listbox"],
    [role="dialog"] {
        background-color: #303030 !important;
        color: #ffffff !important;
    }

    [data-baseweb="menu"] *,
    [role="listbox"] * {
        color: #ffffff !important;
    }

    code,
    pre {
        background-color: #303030 !important;
        color: #eeeeee !important;
    }

    a {
        color: #8ab4f8 !important;
    }

    hr {
        border-color: #444444 !important;
    }

    /* Dark mode download button visibility fix */
    [data-testid="stDownloadButton"] button {
        background-color: #343434 !important;
        color: #ffffff !important;
        border: 1px solid #666666 !important;
        opacity: 1 !important;
    }

    [data-testid="stDownloadButton"] button * {
        color: #ffffff !important;
        opacity: 1 !important;
    }

    [data-testid="stDownloadButton"] button:hover {
        background-color: #484848 !important;
        border-color: #888888 !important;
    }



    /* Dark mode natural chat spacing */
    [data-testid="stChatMessage"] {
        padding: 0 !important;
        margin: 0.5rem 0 0.8rem 0 !important;
        background: transparent !important;
        border: none !important;
    }

    [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] {
        padding: 0.25rem 0.75rem !important;
        margin: 0 !important;
        line-height: 1.6 !important;
        box-sizing: border-box !important;
    }

    </style>
    """, unsafe_allow_html=True)



if st.sidebar.button("＋ New Chat", use_container_width=True):

    st.session_state.current_conversation_id = None
    st.session_state.messages = []

    st.rerun()

st.sidebar.divider()

st.sidebar.markdown("### Recent Chats")

search_query = st.sidebar.text_input(
    "🔍 Search chats",
    placeholder="Search by title or message...",
    key="chat_search_query"
)

if search_query.strip():
    conversations = search_conversations(search_query.strip())
else:
    conversations = get_conversations()

if conversations:
    for conversation_id, title in conversations:

        chat_col, menu_col = st.sidebar.columns([0.85, 0.15])

        with chat_col:
            if st.button(
                title,
                key=f"chat_{conversation_id}",
                use_container_width=True
            ):
                st.session_state.current_conversation_id = conversation_id
                st.session_state.messages = load_messages(conversation_id)
                st.session_state.pop("rename_chat_id", None)
                st.rerun()

        with menu_col:
            with st.popover("⋮", use_container_width=True):
                if st.button(
                    "✏️ Rename",
                    key=f"rename_{conversation_id}",
                    use_container_width=True
                ):
                    st.session_state.rename_chat_id = conversation_id
                    st.rerun()

                if st.button(
                    "🗑️ Delete",
                    key=f"delete_{conversation_id}",
                    use_container_width=True
                ):
                    delete_conversation(conversation_id)

                    if st.session_state.current_conversation_id == conversation_id:
                        st.session_state.current_conversation_id = None
                        st.session_state.messages = []

                    st.session_state.pop("rename_chat_id", None)
                    st.rerun()

        if st.session_state.get("rename_chat_id") == conversation_id:
            new_title = st.sidebar.text_input(
                "New chat title",
                value=title,
                key=f"rename_input_{conversation_id}"
            )

            save_col, cancel_col = st.sidebar.columns(2)

            with save_col:
                if st.button("Save", key=f"save_rename_{conversation_id}"):
                    if new_title.strip():
                        rename_conversation(conversation_id, new_title.strip())
                        st.session_state.pop("rename_chat_id", None)
                        st.rerun()
                    else:
                        st.sidebar.warning("Title cannot be empty.")

            with cancel_col:
                if st.button("Cancel", key=f"cancel_rename_{conversation_id}"):
                    st.session_state.pop("rename_chat_id", None)
                    st.rerun()

else:
    if search_query.strip():
        st.sidebar.caption("No matching conversations found.")
    else:
        st.sidebar.caption("Your chats will appear here.")

st.sidebar.divider()

st.sidebar.caption("Powered by Google Gemini")


# =====================================
# 7. MAIN HEADER
# =====================================

header_col, share_col = st.columns([0.82, 0.18])

with header_col:
    st.markdown(
        "<h3 style='color:#202123;'>My AI</h3>",
        unsafe_allow_html=True
    )

with share_col:
    if st.session_state.current_conversation_id:
        if st.button("↗ Share", use_container_width=True):
            try:
                share_url = create_share_link(
                    st.session_state.current_conversation_id
                )
                st.session_state.share_url = share_url
                st.session_state.share_url_conversation = (
                    st.session_state.current_conversation_id
                )
            except Exception as e:
                st.error(f"Could not create share link: {e}")

if (
    st.session_state.get("share_url")
    and st.session_state.get("share_url_conversation")
        == st.session_state.current_conversation_id
):
    st.success("Your share link is ready!")

    st.code(st.session_state.share_url, language=None)

    st.caption(
        "Anyone with this link can read this conversation."
    )

    if st.button("🚫 Revoke Share Link", key="revoke_share_link"):
        revoke_share_links(
            st.session_state.current_conversation_id
        )

        st.session_state.pop("share_url", None)
        st.session_state.pop("share_url_conversation", None)

        st.success("Share link revoked successfully!")
        st.rerun()

if st.session_state.current_conversation_id:
    st.caption("Previous conversation")


# =====================================
# 8. WELCOME SCREEN
# =====================================

if not st.session_state.messages:

    st.markdown(
        '<div class="main-heading">What can I help with?</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="main-subheading">'
        'Ask questions, upload documents, or explore ideas.'
        '</div>',
        unsafe_allow_html=True
    )

    col1, col2 = st.columns(2)

    with col1:

        st.markdown("""
        <div class="suggestion-card">
            <strong>📚 Learn something new</strong>
            <p>Explain Artificial Intelligence.</p>
        </div>

        <div class="suggestion-card">
            <strong>📄 Analyze a PDF</strong>
            <p>Summarize my uploaded document.</p>
        </div>
        """, unsafe_allow_html=True)

    with col2:

        st.markdown("""
        <div class="suggestion-card">
            <strong>💻 Programming help</strong>
            <p>Explain Python programming.</p>
        </div>

        <div class="suggestion-card">
            <strong>🖼️ Understand an image</strong>
            <p>Describe an uploaded photograph.</p>
        </div>
        """, unsafe_allow_html=True)


# =====================================
# 9. DISPLAY CHAT MESSAGES
# =====================================

for message in st.session_state.messages:

    avatar = "👤" if message["role"] == "user" else "🤖"

    with st.chat_message(message["role"], avatar=avatar):

        st.markdown(message["content"])

        if message["role"] == "assistant":

            speech_text = json.dumps(message["content"])

            st.components.v1.html(
                f"""
                <button id="read-aloud-btn"
                    style="
                        border: 1px solid #dddddd;
                        border-radius: 20px;
                        padding: 6px 14px;
                        background: white;
                        color: #333333;
                        cursor: pointer;
                        font-size: 13px;
                    ">
                    🔊 Read Aloud
                </button>

                <script>
                    const text = {speech_text};
                    const button = document.getElementById("read-aloud-btn");

                    button.onclick = function() {{
                        if (!window.speechSynthesis) {{
                            button.innerText = "Voice not supported";
                            return;
                        }}

                        window.speechSynthesis.cancel();

                        const speech = new SpeechSynthesisUtterance(text);
                        speech.onstart = () => button.innerText = "⏹ Stop Reading";
                        speech.onend = () => button.innerText = "🔊 Read Aloud";

                        button.onclick = function() {{
                            window.speechSynthesis.cancel();
                            button.innerText = "🔊 Read Aloud";
                            button.onclick = arguments.callee;
                        }};

                        window.speechSynthesis.speak(speech);
                    }};
                </script>
                """,
                height=48
            )

            rating = st.feedback(
                "thumbs",
                key="feedback_" + str(message["id"])
            )

            if rating is not None:
                save_feedback(message["id"], rating)
                st.toast("Thanks for your feedback!")

        for attachment in message.get("attachments", []):

            st.caption(f"📎 {attachment['filename']}")



# =====================================

# 10. CUSTOM CHAT COMPOSER
# =====================================

if "composer_version" not in st.session_state:
    st.session_state.composer_version = 0

composer_version = st.session_state.composer_version

# Put an optimized prompt into the text box before creating the widget.
if "pending_optimized_prompt" in st.session_state:
    st.session_state[f"composer_text_{composer_version}"] = (
        st.session_state.pop("pending_optimized_prompt")
    )

with st.container(border=True):

    upload_col, text_col, mode_col, optimize_col, mic_col, send_col = st.columns(
        [0.08, 0.38, 0.20, 0.14, 0.10, 0.10],
        vertical_alignment="center"
    )

    with upload_col:
        uploaded_files = st.file_uploader(
            "＋",
            type=["pdf", "png", "jpg", "jpeg", "webp"],
            accept_multiple_files=True,
            max_upload_size=20,
            label_visibility="collapsed",
            key=f"composer_files_{composer_version}"
        )

    with text_col:
        typed_message = st.text_input(
            "Message My AI",
            placeholder="Message My AI...",
            label_visibility="collapsed",
            key=f"composer_text_{composer_version}"
        )

    with mode_col:
        prompt_mode = st.selectbox(
            "Optimization mode",
            ["Professional", "Coding", "Detailed", "Simple"],
            format_func=lambda mode: {
                "Professional": "💼 Pro",
                "Coding": "💻 Code",
                "Detailed": "📝 Detail",
                "Simple": "✂️ Simple"
            }[mode],
            label_visibility="collapsed",
            key=f"prompt_mode_{composer_version}"
        )

    with optimize_col:
        optimize_clicked = st.button(
            "✨",
            use_container_width=True,
            help="Optimize your prompt"
        )

    with mic_col:
        recorded_audio = mic_recorder(
            start_prompt="",
            stop_prompt="",
            just_once=True,
            use_container_width=True,
            format="wav",
            key=f"composer_mic_{composer_version}"
        )

    with send_col:
        send_clicked = st.button(
            "↑",
            use_container_width=True,
            type="primary",
            help="Send message"
        )

if optimize_clicked:

    original_prompt = (typed_message or "").strip()

    if not original_prompt:
        st.warning("Please type a prompt before optimizing.")
        st.stop()

    try:
        with st.spinner("✨ Improving your prompt..."):

            optimization_response = client.models.generate_content(
                model=MODEL_NAME,
                contents=(
                    "You are an expert prompt engineer. Rewrite the user's "
                    "prompt according to this selected mode.\n\n"
                    "Selected mode: " + prompt_mode + "\n"
                    "Mode instructions:\n"
                    + {
                        "Professional": (
                            "Rewrite in polished, professional language. Improve "
                            "clarity, grammar and structure. Preserve the original intent."
                        ),
                        "Coding": (
                            "Make this a programming-focused request. For concept "
                            "questions, request a programmer-oriented explanation "
                            "and a relevant code example. For coding tasks, preserve "
                            "the requested programming language and requirements."
                        ),
                        "Detailed": (
                            "Expand this into a comprehensive request. Include "
                            "relevant context, step-by-step explanations, examples, "
                            "practical applications and a useful output structure."
                        ),
                        "Simple": (
                            "Make this a short, direct question using very easy "
                            "everyday English. Preserve the original meaning. "
                            "Do not add code requirements, extra questions or "
                            "unnecessary technical details."
                        )
                    }[prompt_mode]
                    + "\n\nPreserve the original meaning. Correct spelling "
                    "and grammar. Do not answer the prompt. Return only the "
                    "improved prompt.\n\nOriginal prompt:\n"
                    + original_prompt
                ),
                config=types.GenerateContentConfig(
                    max_output_tokens=1000,
                    temperature=0.3
                )
            )

            improved_prompt = (optimization_response.text or "").strip()

        if not improved_prompt:
            st.error("Gemini could not improve this prompt. Please try again.")
            st.stop()

        st.session_state.pending_optimized_prompt = improved_prompt
        st.toast("✨ Prompt optimized!")
        st.rerun()

    except Exception as error:
        st.error("Prompt optimization failed. Please try again.")
        print("Prompt optimization error:", error)
        st.stop()


voice_audio_bytes = None

if recorded_audio and recorded_audio.get("bytes"):
    voice_audio_bytes = recorded_audio["bytes"]

if voice_audio_bytes or send_clicked:

    if voice_audio_bytes:

        try:
            with st.spinner("Converting your voice to text..."):

                transcript_response = client.models.generate_content(
                    model=MODEL_NAME,
                    contents=[
                        types.Part.from_bytes(
                            data=voice_audio_bytes,
                            mime_type="audio/wav"
                        ),
                        "Transcribe the spoken words accurately. "
                        "Return only the transcription."
                    ]
                )

                prompt_text = (transcript_response.text or "").strip()

            if not prompt_text:
                st.warning("I couldn't recognize your speech. Please try again.")
                st.stop()

            st.info("🎤 Recognized: " + prompt_text)

        except Exception as error:
            st.error("Voice transcription failed. Please try again.")
            print("Voice transcription error:", error)
            st.stop()

        uploaded_files = []

    else:
        prompt_text = (typed_message or "").strip()
        uploaded_files = uploaded_files or []

    # Allow file-only messages
    if not prompt_text and uploaded_files:
        prompt_text = "Please analyze the attached file(s)."

    if not prompt_text and not uploaded_files:
        st.warning("Please type a message, record your voice, or attach a file.")
        st.stop()

    total_size = sum(file.size for file in uploaded_files)

    if total_size > MAX_UPLOAD_MB * 1024 * 1024:

        st.error("Please keep the total uploaded files under 20 MB.")

    else:

        # Create conversation if necessary
        if st.session_state.current_conversation_id is None:

            if prompt_text:
                try:
                    title_response = client.models.generate_content(
                        model=MODEL_NAME,
                        contents=(
                            "Create a short title of 2 to 5 words for this "
                            "chat message. Return only the title, without "
                            "quotation marks or explanation.\n\n"
                            f"Message: {prompt_text[:1000]}"
                        ),
                        config=types.GenerateContentConfig(
                            max_output_tokens=30,
                            temperature=0.2
                        )
                    )

                    title = (title_response.text or "").strip()
                    title = title.strip().strip('"').strip("'")
                    title = " ".join(title.split())[:50]

                    if not title:
                        raise ValueError("Gemini returned an empty title.")

                except Exception as error:
                    print("Title generation error:", error)
                    title = " ".join(prompt_text.split()[:6])[:50]

            else:
                title = "Uploaded Files"

            conversation_id = create_conversation(title)
            st.session_state.current_conversation_id = conversation_id

        conversation_id = st.session_state.current_conversation_id

        # Save user message
        message_id = save_message(
            conversation_id,
            "user",
            prompt_text
        )

        # Save uploaded attachments
        for file in uploaded_files:
            save_attachment(
                message_id,
                conversation_id,
                file
            )

        # Reload conversation with attachments
        st.session_state.messages = load_messages(conversation_id)

        # Prepare Gemini history
        history = []

        for message in st.session_state.messages:

            role = "user" if message["role"] == "user" else "model"

            parts = [
                types.Part.from_text(text=message["content"])
            ]

            for attachment in message.get("attachments", []):

                file_path = Path(attachment["file_path"])

                if file_path.exists():
                    parts.append(
                        types.Part.from_bytes(
                            data=file_path.read_bytes(),
                            mime_type=attachment["mime_type"]
                        )
                    )

            history.append(
                types.Content(
                    role=role,
                    parts=parts
                )
            )

        # Display user message and attachments
        with st.chat_message("user", avatar="👤"):

            st.markdown(prompt_text)

            for file in uploaded_files:
                st.caption(f"📎 {file.name}")

        # Generate AI response
        with st.chat_message("assistant", avatar="🤖"):

            try:
                answer = generate_with_retry(history, prompt_mode)

                if answer:
                    st.markdown(answer)
                else:
                    answer = "Sorry, Gemini returned an empty response."
                    st.warning(answer)

            except Exception as e:

                answer = (
                    "Sorry, I couldn't process your request. "
                    "Please try again."
                )

                st.error(answer)
                print("Gemini API Error:", e)

        # Save AI response
        save_message(
            conversation_id,
            "assistant",
            answer
        )

        st.session_state.messages = load_messages(conversation_id)

        # Clear the composer for the next message
        st.session_state.composer_version += 1

        st.rerun()


# =====================================

# 12. DOWNLOAD CHAT
# =====================================

if st.session_state.messages:

    st.divider()

    chat_text = "MY AI CHATBOT - CONVERSATION\n"
    chat_text += "=" * 40 + "\n\n"

    for message in st.session_state.messages:

        if message["role"] == "user":
            chat_text += "YOU:\n"
        else:
            chat_text += "AI ASSISTANT:\n"

        chat_text += message["content"] + "\n"

        for attachment in message.get("attachments", []):
            chat_text += f"ATTACHMENT: {attachment['filename']}\n"

        chat_text += "\n"

    st.download_button(
        label="📥 Download Conversation",
        data=chat_text,
        file_name="my_ai_chatbot_conversation.txt",
        mime="text/plain"
    )
