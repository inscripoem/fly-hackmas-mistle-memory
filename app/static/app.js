(() => {
  "use strict";

  const tellForm = document.getElementById("tell-form");
  const tellText = document.getElementById("tell-text");
  const tellReply = document.getElementById("tell-reply");
  const askForm = document.getElementById("ask-form");
  const askText = document.getElementById("ask-text");
  const askReply = document.getElementById("ask-reply");
  const bookList = document.getElementById("book-list");
  const bookNote = document.getElementById("book-note");

  async function api(path, body) {
    const options = body === undefined
      ? { method: "GET" }
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        };
    const response = await fetch(path, options);
    const data = await response.json().catch(() => ({ ok: false, error: "bad JSON" }));
    if (!response.ok) {
      throw new Error(data.error || `HTTP ${response.status}`);
    }
    return data;
  }

  function showReply(node, text, isError) {
    node.textContent = text;
    node.classList.toggle("error", Boolean(isError));
  }

  function renderBook(entries) {
    bookList.textContent = "";
    if (!entries.length) {
      const li = document.createElement("li");
      li.textContent = "The Big Red Book is empty. Tell Santa something!";
      bookList.appendChild(li);
      return;
    }
    for (const entry of entries) {
      const li = document.createElement("li");
      const badge = document.createElement("span");
      badge.className = `badge ${entry.kind || "nice"}`;
      badge.textContent = entry.kind || "note";
      li.appendChild(badge);

      const who = document.createElement("strong");
      who.textContent = `${entry.person || "you"}: `;
      li.appendChild(who);

      const text = document.createElement("span");
      text.textContent = entry.text || "";
      li.appendChild(text);

      const meta = document.createElement("span");
      meta.className = "meta";
      meta.textContent = entry.created_at || "";
      li.appendChild(meta);

      bookList.appendChild(li);
    }
  }

  async function refreshBook() {
    try {
      const data = await api("/api/list");
      renderBook(data.entries || []);
      bookNote.textContent = "";
    } catch (error) {
      bookNote.textContent = "Could not reach the North Pole — showing the last known list.";
    }
  }

  tellForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const text = tellText.value.trim();
    if (!text) {
      showReply(tellReply, "Santa needs words, not silence!", true);
      return;
    }
    const button = tellForm.querySelector("button");
    button.disabled = true;
    showReply(tellReply, "Sending a letter up the chimney...", false);
    try {
      const data = await api("/api/tell", { text });
      let reply = data.reply || "(no reply)";
      if (data.ok && data.state_saved === false) {
        reply += "\n(Note: the Big Red Book on the Sprite disk could not be saved.)";
      }
      showReply(tellReply, reply, !data.ok);
      if (data.ok) {
        if (tellText.value.trim() === text) {
          tellText.value = "";
        }
        await refreshBook();
      }
    } catch (error) {
      showReply(tellReply, `ERROR: ${error.message}`, true);
    } finally {
      button.disabled = false;
    }
  });

  askForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const question = askText.value.trim();
    if (!question) {
      showReply(askReply, "Ask Santa a question first!", true);
      return;
    }
    const button = askForm.querySelector("button");
    button.disabled = true;
    showReply(askReply, "Shaking the crystal snow globe...", false);
    try {
      const data = await api("/api/ask", { question });
      showReply(askReply, data.reply || "(no reply)", !data.ok);
    } catch (error) {
      showReply(askReply, `ERROR: ${error.message}`, true);
    } finally {
      button.disabled = false;
    }
  });

  refreshBook();
})();
