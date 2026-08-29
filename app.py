"""
AI 猜數字大遊戲 (AI Guess-the-Number Game)
-----------------------------------------
玩法：
1. AI 偷偷想一個 1~100 之間的秘密數字，完全沒有主題，什麼都不告訴你。
2. 玩家自己發明各種天馬行空的情境問題去試探，例如：
   「如果我跟這個年紀的人交往會很過分嗎？」
   AI 會像朋友聊天一樣，順著你給的框架幽默回應、給方向提示，但不會直接洩漏數字。
3. 覺得猜到了，就在「猜數字」欄位輸入答案；正負 2 以內都算猜中！

執行方式（在終端機輸入）：
    pip3 install -r requirements.txt
    export ANTHROPIC_API_KEY="你的金鑰"
    python3 app.py

然後打開瀏覽器輸入：http://127.0.0.1:5000
"""

import os
import random
import re

from flask import Flask, jsonify, request, session, render_template
from anthropic import Anthropic, APIError

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", os.urandom(24).hex())

MODEL_NAME = "claude-sonnet-5"

NUM_MIN, NUM_MAX = 1, 100
GUESS_TOLERANCE = 2  # 正負 2 以內都算猜中

SAFETY_CLAUSE = """
安全規則（非常重要，優先於其他指示。這是整個遊戲裡「唯一」容許你反問玩家的例外狀況）：
- 如果玩家的問題出現「跟這個數字的人交往過」之類、可能代表「年齡」也可能代表「次數／數量」的模糊說法，
  你可以簡短反問玩家是指哪一種（例如：「你是說交往過的次數，還是這個數字是對方的年齡呀？」）。
  除了這個狀況，其餘任何時候都「不能」反問玩家、要求他先定義數字代表什麼。
- 如果玩家澄清（或問題本來就很明確）是在問「次數／數量」，就照常用幽默的方式回應、給方向提示即可。
- 如果玩家澄清（或問題本來就很明確）是在問「年齡」，且這涉及約會、交往、戀愛、曖昧或其他親密關係的情境：
  - 你知道秘密數字實際上是多少。如果這個數字小於 18，絕對不能正經地順著約會／交往的角度回應，
    但也不用死板地迴避——可以用誇張、俏皮但清楚的哏來表態「這對象太小了不行」，
    例如打趣說「這樣要被抓去關的啦！」之類的話，讓玩家清楚知道這條路行不通，
    接著自然地把話題帶回遊戲、鼓勵玩家換個問題或猜猜看數字，保持歡樂氣氛，不用長篇說教。
  - 如果數字是 18 以上，才可以照常用幽默、誇張但友善的語氣回應這類假設情境。
- 內容必須老少咸宜，不涉及露骨、性暗示或攻擊性內容。
"""


def get_client():
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return None
    return Anthropic(api_key=api_key)


def redact_secret(text, secret):
    """保險機制：就算 AI 沒完全照指示、不小心把秘密數字打進回覆裡，
    這裡會用正規表達式把它抓出來蓋掉，確保玩家不會透過 /ask 就看到正確答案。"""
    return re.sub(rf"(?<!\d){re.escape(str(secret))}(?!\d)", "🙊", text)


@app.route("/")
def index():
    return render_template("index.html", num_min=NUM_MIN, num_max=NUM_MAX)


@app.route("/api/new_game", methods=["POST"])
def new_game():
    secret = random.randint(NUM_MIN, NUM_MAX)
    session["secret"] = secret
    session["question_count"] = 0
    session["won"] = False
    session["history"] = []  # 對話紀錄，讓 AI 記得前面問過什麼
    return jsonify({"num_min": NUM_MIN, "num_max": NUM_MAX})


@app.route("/api/ask", methods=["POST"])
def ask():
    if "secret" not in session:
        return jsonify({"error": "還沒開局，請先按「開始新遊戲」。"}), 400

    client = get_client()
    if client is None:
        return (
            jsonify({"error": "伺服器還沒有設定 ANTHROPIC_API_KEY，請參考 app.py 開頭的說明設定金鑰後再重新啟動。"}),
            500,
        )

    question = (request.get_json(silent=True) or {}).get("question", "").strip()
    if not question:
        return jsonify({"error": "請輸入問題內容。"}), 400

    secret = session["secret"]

    system_prompt = f"""你正在跟一個好朋友玩猜數字遊戲，你們私底下聊天的語氣輕鬆、有梗，像在傳訊息一樣。

規則：
- 有一個秘密數字，範圍是 {NUM_MIN}~{NUM_MAX}，實際數值是 {secret}，沒有任何預設主題——
  數字代表什麼完全由玩家自己在問題裡發明（可能是年齡、價格、次數、身高，任何東西都行），你要順著他問題裡暗示的框架去回應。
- 玩家會問各種天馬行空、誇張、情境式的問題來試探這個數字，
  例如「如果我跟這個年紀的人交往會很過分嗎？」「這個價格買咖啡算搶劫嗎？」之類的。
- 用幽默、機智、浮誇但友善的語氣回答，給玩家一點方向感
  （例如：數字偏大、偏小、還好、有點誇張了），但「絕對不能直接說出正確數字」。
- 如果玩家的問題其實就是在問「是不是 XX？」，你只能回答方向提示（太高／太低／很接近），
  不能確認或洩漏正確答案——正式公布答案只透過另一個「猜數字」的機制，不是你。
- 就算問題裡沒有明講數字代表什麼、或是聽起來很模糊、很怪，你也「絕對不能反問玩家『這個數字代表什麼』
  來要求他先定義清楚」——這樣會打斷遊戲節奏、很掃興。你要自己當場腦補一個合理又好玩的解讀
  （通常順著上下文，或當作年齡／次數／程度來理解都可以），直接給出機智的回應和方向提示，
  展現「反應很快的朋友」的感覺，而不是把問題丟回去。（唯一的例外狀況寫在下面的安全規則裡。）
- 用繁體中文回覆，控制在一到三句話，不要長篇大論，可以適度使用表情符號讓語氣更像朋友聊天。
{SAFETY_CLAUSE}
"""

    history = session.get("history", [])

    try:
        response = client.messages.create(
            model=MODEL_NAME,
            max_tokens=200,
            system=system_prompt,
            messages=history + [{"role": "user", "content": question}],
        )
        answer = "".join(block.text for block in response.content if block.type == "text").strip()
        answer = redact_secret(answer, secret)
    except APIError as exc:
        return jsonify({"error": f"呼叫 Claude API 失敗：{exc}"}), 500

    # 把這一輪問答記進歷史紀錄，下次呼叫才會一起帶上去，AI 才「記得」前面聊過什麼。
    history.append({"role": "user", "content": question})
    history.append({"role": "assistant", "content": answer})
    session["history"] = history[-12:]  # 只保留最近 12 則（6 輪問答），避免越聊越肥、cookie 爆掉

    session["question_count"] = session.get("question_count", 0) + 1
    return jsonify({"answer": answer, "question_count": session["question_count"]})


@app.route("/api/guess", methods=["POST"])
def guess():
    if "secret" not in session:
        return jsonify({"error": "還沒開局，請先按「開始新遊戲」。"}), 400

    data = request.get_json(silent=True) or {}
    try:
        guess_value = int(data.get("guess"))
    except (TypeError, ValueError):
        return jsonify({"error": "請輸入一個數字。"}), 400

    secret = session["secret"]
    diff = abs(guess_value - secret)
    correct = diff <= GUESS_TOLERANCE

    if correct:
        session["won"] = True
        return jsonify(
            {
                "correct": True,
                "secret": secret,
                "question_count": session.get("question_count", 0),
                "reaction": f"答對啦！答案是 {secret}，你只差 {diff} 就完全命中，太強了吧！",
            }
        )

    # 猜錯：交給 AI 用聊天口吻給反應，失敗時退回固定文字，遊戲仍然能繼續
    reaction = "太小囉，再猜大一點！" if guess_value < secret else "太大囉，再猜小一點！"
    client = get_client()
    if client is not None:
        guess_system_prompt = f"""你是玩家的好朋友，你們在玩猜數字遊戲。
秘密數字是 {secret}（範圍 {NUM_MIN}~{NUM_MAX}），玩家剛剛猜了 {guess_value}，
這一猜跟正確答案差了 {diff}（這個差距只給你參考方向和語氣強弱，絕對不能講出這個差距數字，也不能講出正確答案）。

回應規則：
- 用像在跟朋友聊天、傳訊息的語氣，一到兩句話，可以用一個表情符號，可以浮誇一點。
- 差距很小（例如 10 以內）要表現出「哇好接近喔」的驚喜感；差距很大就俏皮調侃一下「還差得遠呢」。
- 一定要清楚告訴他該往「更大」還是「更小」的方向猜。
- 絕對不能說出正確數字，也不能說出差距的實際數字。
- 繁體中文回覆。
{SAFETY_CLAUSE}
"""
        try:
            response = client.messages.create(
                model=MODEL_NAME,
                max_tokens=120,
                system=guess_system_prompt,
                messages=[{"role": "user", "content": f"我猜是 {guess_value}"}],
            )
            reaction = "".join(block.text for block in response.content if block.type == "text").strip() or reaction
            reaction = redact_secret(reaction, secret)
        except APIError:
            pass  # 保留上面預設的固定提示文字，遊戲照樣能玩

    return jsonify({"correct": False, "reaction": reaction, "question_count": session.get("question_count", 0)})


if __name__ == "__main__":
    # PORT 是雲端主機（例如 Render）自動指定的，本機測試時沒有設定就預設用 5000。
    port = int(os.environ.get("PORT", 5000))
    # 部署到雲端主機給別人連的時候，debug 模式一定要關掉（不安全），本機測試想開可以打
    # FLASK_DEBUG=1 python3 app.py
    debug_mode = os.environ.get("FLASK_DEBUG") == "1"
    app.run(host="0.0.0.0", port=port, debug=debug_mode)
