const newGameBtn = document.getElementById("new-game-btn");
const themeInfo = document.getElementById("theme-info");
const setupPanel = document.getElementById("setup-panel");
const gamePanel = document.getElementById("game-panel");
const chat = document.getElementById("chat");
const askForm = document.getElementById("ask-form");
const questionInput = document.getElementById("question-input");
const guessForm = document.getElementById("guess-form");
const guessInput = document.getElementById("guess-input");
const statusLine = document.getElementById("status-line");

let gameOver = false;

function addBubble(text, kind) {
  const el = document.createElement("div");
  el.className = `bubble ${kind}`;
  el.textContent = text;
  chat.appendChild(el);
  chat.scrollTop = chat.scrollHeight;
  return el;
}

function addImageBubble(src, alt) {
  const wrap = document.createElement("div");
  wrap.className = "bubble ai image-bubble";
  const img = document.createElement("img");
  img.src = src;
  img.alt = alt;
  wrap.appendChild(img);
  chat.appendChild(wrap);
  chat.scrollTop = chat.scrollHeight;
}

function setBusy(busy) {
  [...askForm.querySelectorAll("input,button"), ...guessForm.querySelectorAll("input,button")]
    .forEach((el) => (el.disabled = busy));
}

async function postJSON(url, body) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error || "發生未知錯誤");
  }
  return data;
}

newGameBtn.addEventListener("click", async () => {
  setBusy(true);
  statusLine.textContent = "";
  try {
    const data = await postJSON("/api/new_game");
    themeInfo.textContent = `AI 已經想好一個 ${data.num_min}~${data.num_max} 之間的數字了，快問問題套線索吧！`;
    gamePanel.classList.remove("hidden");
    chat.innerHTML = "";
    addBubble(`遊戲開始！我心裡有一個 ${data.num_min}~${data.num_max} 之間的數字，沒有任何主題喔，你要用什麼角度問都可以～`, "system");
    gameOver = false;
    questionInput.focus();
  } catch (err) {
    themeInfo.textContent = `⚠️ ${err.message}`;
  } finally {
    setBusy(false);
  }
});

askForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const question = questionInput.value.trim();
  if (!question || gameOver) return;

  addBubble(question, "user");
  questionInput.value = "";
  setBusy(true);
  try {
    const data = await postJSON("/api/ask", { question });
    addBubble(data.answer, "ai");
    statusLine.textContent = `已經問了 ${data.question_count} 個問題`;
  } catch (err) {
    addBubble(`⚠️ ${err.message}`, "system");
  } finally {
    setBusy(false);
    questionInput.focus();
  }
});

guessForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const guessValue = guessInput.value;
  if (guessValue === "" || gameOver) return;

  addBubble(`我猜是 ${guessValue}`, "user");
  guessInput.value = "";
  setBusy(true);
  try {
    const data = await postJSON("/api/guess", { guess: guessValue });
    addBubble(data.reaction, "ai");
    if (data.correct) {
      addImageBubble("/static/cat-thumbsup.svg", "貓咪比讚慶祝答對");
      gameOver = true;
      statusLine.textContent = `這局結束囉，總共問了 ${data.question_count} 個問題，按「開始新遊戲」再玩一次！`;
    } else {
      statusLine.textContent = `已經問了 ${data.question_count} 個問題`;
    }
  } catch (err) {
    addBubble(`⚠️ ${err.message}`, "system");
  } finally {
    setBusy(false);
  }
});
