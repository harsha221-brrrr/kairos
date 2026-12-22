const form = document.querySelector("#chat-form");
const input = document.querySelector("#message-input");
const conversation = document.querySelector("#conversation");
const sendButton = document.querySelector("#send-button");
const errorMessage = document.querySelector("#error-message");
const suggestions = document.querySelector("#suggestions");
const history = [];
const studyModes = {
  tutor: {
    description: "Ask a question or tell Kairos what you’re studying.",
    prompts: [
      "Help me understand photosynthesis",
      "Explain this topic at high-school level",
      "I’m stuck on a homework concept",
    ],
  },
  explain: {
    description: "Get a plain-language explanation, example, and quick check.",
    prompts: [
      "Explain Newton’s laws with a simple example",
      "What is opportunity cost?",
      "Explain the chain rule in calculus",
    ],
  },
  quiz: {
    description: "Kairos asks one question at a time and waits for your answer.",
    prompts: [
      "Quiz me on the water cycle",
      "Test me on cell biology",
      "Give me a beginner algebra quiz",
    ],
  },
  practice: {
    description: "Work through a problem with progressive hints, not a skipped solution.",
    prompts: [
      "Help me solve 2x + 5 = 17",
      "Give me a hint for this chemistry problem",
      "Help me practice balancing equations",
    ],
  },
  study_plan: {
    description: "Build a realistic plan with review, practice, and breaks.",
    prompts: [
      "Make a 7-day biology study plan",
      "I have 30 minutes a day for my history exam",
      "Help me plan revision for calculus",
    ],
  },
  flashcards: {
    description: "Turn a topic or your notes into active-recall flashcards.",
    prompts: [
      "Make flashcards for cell organelles",
      "Create cards for key psychology terms",
      "Turn my notes into question-and-answer cards",
    ],
  },
};
const welcomeMessage =
  "Hi, I’m Kairos. What are you studying? Pick a mode above, then we’ll work through it together—one clear step at a time.";

function setStudyMode(mode) {
  if (!studyModes[mode]) return;

  document.querySelectorAll(".mode-button").forEach((button) => {
    const isActive = button.dataset.mode === mode;
    button.classList.toggle("active", isActive);
    button.setAttribute("aria-pressed", String(isActive));
  });

  document.querySelector("#mode-description").textContent = studyModes[mode].description;
  suggestions.replaceChildren();
  for (const prompt of studyModes[mode].prompts) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "suggestion";
    button.textContent = prompt;
    suggestions.append(button);
  }
}

function appendInlineFormatting(container, text) {
  const formatting = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g;
  let cursor = 0;

  for (const match of text.matchAll(formatting)) {
    container.append(document.createTextNode(text.slice(cursor, match.index)));
    const token = match[0];
    const tag = token.startsWith("**") ? "strong" : token.startsWith("`") ? "code" : "em";
    const element = document.createElement(tag);
    element.textContent = token.slice(tag === "strong" ? 2 : 1, tag === "strong" ? -2 : -1);
    container.append(element);
    cursor = match.index + token.length;
  }
  container.append(document.createTextNode(text.slice(cursor)));
}

function appendAssistantContent(container, content) {
  const blocks = content.trim().split(/\n\s*\n/);
  for (const block of blocks) {
    const lines = block.split("\n");
    const bullets = lines.map((line) => line.match(/^\s*[-*]\s+(.+)$/));
    const numbered = lines.map((line) => line.match(/^\s*\d+[.)]\s+(.+)$/));
    const listItems = bullets.every(Boolean) ? bullets : numbered.every(Boolean) ? numbered : null;

    if (listItems) {
      const list = document.createElement(bullets.every(Boolean) ? "ul" : "ol");
      for (const item of listItems) {
        const listItem = document.createElement("li");
        appendInlineFormatting(listItem, item[1]);
        list.append(listItem);
      }
      container.append(list);
      continue;
    }

    const heading = block.match(/^#{1,3}\s+(.+)$/);
    const element = document.createElement(heading ? "h3" : "p");
    if (heading) {
      appendInlineFormatting(element, heading[1]);
    } else {
      lines.forEach((line, index) => {
        if (index > 0) element.append(document.createElement("br"));
        appendInlineFormatting(element, line);
      });
    }
    container.append(element);
  }
}

function addMessage(role, content, options = {}) {
  const article = document.createElement("article");
  article.className = `message ${role}-message`;

  if (role === "assistant") {
    const avatar = document.createElement("div");
    avatar.className = "message-avatar";
    avatar.setAttribute("aria-hidden", "true");
    avatar.textContent = "K";
    article.append(avatar);
  }

  const wrapper = document.createElement("div");
  wrapper.className = "message-content";

  if (options.loading) {
    wrapper.append(document.createElement("p"));
    article.setAttribute("aria-label", "Kairos is thinking");
    const dots = document.createElement("span");
    dots.className = "thinking-dots";
    for (let index = 0; index < 3; index += 1) dots.append(document.createElement("i"));
    wrapper.append(dots);
  } else if (role === "assistant") {
    appendAssistantContent(wrapper, content);
  } else {
    const text = document.createElement("p");
    text.textContent = content;
    wrapper.append(text);
    const time = document.createElement("time");
    time.textContent = "JUST NOW";
    wrapper.append(time);
  }

  article.append(wrapper);
  conversation.append(article);
  conversation.scrollTop = conversation.scrollHeight;
  return article;
}

async function submitMessage(text) {
  const content = text.trim();
  if (!content || sendButton.disabled) return;

  errorMessage.hidden = true;
  history.push({ role: "user", content });
  if (history.length > 20) history.splice(0, history.length - 20);
  addMessage("user", content);
  input.value = "";
  input.style.height = "auto";
  suggestions.hidden = true;
  sendButton.disabled = true;
  const pending = addMessage("assistant", "", { loading: true });

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ messages: history, mode: document.querySelector(".mode-button.active").dataset.mode }),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "The local model could not reply.");

    pending.remove();
    history.push({ role: "assistant", content: result.reply });
    if (history.length > 20) history.splice(0, history.length - 20);
    addMessage("assistant", result.reply);
  } catch (error) {
    pending.remove();
    errorMessage.textContent = error.message || "Could not reach the chatbot.";
    errorMessage.hidden = false;
  } finally {
    sendButton.disabled = false;
    input.focus();
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  submitMessage(input.value);
});

input.addEventListener("input", () => {
  input.style.height = "auto";
  input.style.height = `${Math.min(input.scrollHeight, 140)}px`;
});

input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    form.requestSubmit();
  }
});

suggestions.addEventListener("click", (event) => {
  const button = event.target.closest(".suggestion");
  if (button) submitMessage(button.textContent);
});

document.querySelector("#study-mode-picker").addEventListener("click", (event) => {
  const button = event.target.closest(".mode-button");
  if (button) setStudyMode(button.dataset.mode);
});

document.querySelector("#reset-chat").addEventListener("click", () => {
  history.length = 0;
  conversation.innerHTML = "";
  addMessage("assistant", welcomeMessage);
  errorMessage.hidden = true;
  suggestions.hidden = false;
  input.value = "";
  input.focus();
});

setStudyMode("tutor");

fetch("/api/health")
  .then((response) => response.json())
  .then((status) => {
    document.querySelector("#model-name").textContent = status.model;
  })
  .catch(() => {
    errorMessage.textContent = "The local chatbot server is unavailable.";
    errorMessage.hidden = false;
  });
