import random
from flask import Flask, render_template, request, jsonify
from rusmorph import Analyzer

app = Flask(__name__)
morph = Analyzer()

game_state = {}

RANDOM_WORDS = [
    "КОНСТИТУЦИЯ", "ПРОГРАММИРОВАНИЕ", "АВТОМОБИЛЬ", "БИБЛИОТЕКА",
    "ВОЗДУШНЫЙ", "ГОРИЗОНТ", "ДОСТОПРИМЕЧАТЕЛЬНОСТЬ", "ЕДИНОМЫШЛЕННИК",
    "ЖЕЛЕЗНОДОРОЖНЫЙ", "ЗАПОВЕДНИК", "ИНФОРМАТИКА", "КЛАВИАТУРА",
    "ЛАБОРАТОРИЯ", "МАТЕМАТИКА", "НАБЛЮДЕНИЕ", "ОБОРУДОВАНИЕ",
    "ПУТЕШЕСТВИЕ", "РАСТЕНИЕ", "СТРОИТЕЛЬСТВО", "ТЕЛЕВИДЕНИЕ",
    "УНИВЕРСИТЕТ", "ФОТОГРАФИЯ", "ХУДОЖЕСТВЕННЫЙ", "ЦЕНТРАЛЬНЫЙ",
    "ЧЕЛОВЕЧЕСТВО", "ШКОЛЬНИК", "ЭЛЕКТРИЧЕСТВО", "ЮБИЛЕЙНЫЙ",
    "ЯРМАРОЧНЫЙ", "АРХИТЕКТУРА", "ВОДОПРОВОД", "ГОСУДАРСТВО",
]

DIFFICULTY_TIME = {
    "easy": 30,
    "medium": 20,
    "hard": 10,
}


def letter_pool(word):
    pool = {}
    for ch in word.upper():
        if ch.isalpha():
            pool[ch] = pool.get(ch, 0) + 1
    return pool


def can_build(attempt, pool):
    available = pool.copy()
    problems = []
    for ch in attempt.upper():
        if available.get(ch, 0) == 0:
            problems.append(ch)
        else:
            available[ch] -= 1
    return (len(problems) == 0), problems


# ---------- Главное меню ----------
@app.route("/")
def menu():
    return render_template("menu.html")


# ---------- Игра в слова ----------
@app.route("/wordgame")
def wordgame():
    return render_template("wordgame.html")


@app.route("/start", methods=["POST"])
def start():
    data = request.get_json()
    mode = data.get("mode", "custom")
    difficulty = data.get("difficulty", "medium")

    if difficulty not in DIFFICULTY_TIME:
        difficulty = "medium"

    if mode == "random":
        candidates = [w for w in RANDOM_WORDS if morph.word_is_known(w.lower())]
        if not candidates:
            candidates = RANDOM_WORDS
        word = random.choice(candidates).upper()
    else:
        word = data.get("word", "").strip()
        if len(word) < 7 or not word.isalpha():
            return jsonify({
                "ok": False,
                "error": "Введите одно слово из букв, длиной не менее 7 символов."
            })
        word = word.upper()

    pool = letter_pool(word)

    game_state.clear()
    game_state.update({
        "base_word": word,
        "pool": pool,
        "players": {},
        "scores": {},
        "current_player": 0,
        "started": False,
        "difficulty": difficulty,
        "turn_time": DIFFICULTY_TIME[difficulty],
        "used_words": set(),
        "player_words": {"1": [], "2": []},
    })

    return jsonify({
        "ok": True,
        "base_word": word,
        "all_letters": " ".join(word),
        "pool_display": " ".join(f"{k}({v})" for k, v in sorted(pool.items())),
        "random": mode == "random",
        "difficulty": difficulty,
        "turn_time": DIFFICULTY_TIME[difficulty],
    })


@app.route("/players", methods=["POST"])
def set_players():
    data = request.get_json()
    name1 = data.get("name1", "").strip()
    name2 = data.get("name2", "").strip()

    if not name1 or not name2:
        return jsonify({"ok": False, "error": "Введите имена обоих игроков."})
    if name1.lower() == name2.lower():
        return jsonify({"ok": False, "error": "Имена игроков должны различаться."})

    game_state["players"] = {"1": name1, "2": name2}
    game_state["scores"] = {"1": 0, "2": 0}
    game_state["current_player"] = 1
    game_state["started"] = True
    game_state["used_words"] = set()
    game_state["player_words"] = {"1": [], "2": []}

    return jsonify({
        "ok": True,
        "players": game_state["players"],
        "scores": game_state["scores"],
        "current_player": 1,
        "turn_time": game_state["turn_time"],
        "difficulty": game_state["difficulty"],
    })


@app.route("/turn", methods=["POST"])
def turn():
    if not game_state.get("started"):
        return jsonify({"ok": False, "error": "Игра ещё не начата."})

    data = request.get_json()
    attempt = data.get("word", "").strip()
    timeout = data.get("timeout", False)

    current = game_state["current_player"]
    current_name = game_state["players"][str(current)]

    if timeout:
        next_player = 3 - current
        game_state["current_player"] = next_player
        return jsonify({
            "ok": True,
            "timeout": True,
            "message": f"⏰ Время вышло! {current_name} получает 0 очков.",
            "scores": game_state["scores"],
            "next_player": next_player,
            "next_player_name": game_state["players"][str(next_player)],
            "points": 0,
        })

    if attempt.lower() == "пас":
        next_player = 3 - current
        game_state["current_player"] = next_player
        return jsonify({
            "ok": True,
            "message": f"{current_name} пропускает ход.",
            "scores": game_state["scores"],
            "next_player": next_player,
            "next_player_name": game_state["players"][str(next_player)],
            "points": 0,
        })

    if not attempt.isalpha():
        return jsonify({"ok": False, "error": "Это не слово. Попробуйте ещё раз."})

    attempt_upper = attempt.upper()

    if attempt_upper in game_state["used_words"]:
        return jsonify({
            "ok": False,
            "error": f"Слово «{attempt}» уже было использовано! Попробуйте другое."
        })

    ok, problems = can_build(attempt_upper, game_state["pool"])
    if not ok:
        return jsonify({
            "ok": False,
            "error": "Вы пытались использовать буквы, которых нет в исходном слове! "
                     f"Проблемные буквы: {', '.join(sorted(set(problems)))}"
        })

    if not morph.word_is_known(attempt_upper.lower()):
        return jsonify({
            "ok": False,
            "error": f"Слова «{attempt}» нет в русском словаре! Попробуйте другое слово."
        })

    points = len(attempt_upper)
    game_state["scores"][str(current)] += points
    game_state["used_words"].add(attempt_upper)
    game_state["player_words"][str(current)].append({
        "word": attempt_upper,
        "points": points,
    })

    next_player = 3 - current
    game_state["current_player"] = next_player

    return jsonify({
        "ok": True,
        "message": f"✅ ОК! {current_name} получает {points} очк(ов).",
        "points": points,
        "scores": game_state["scores"],
        "next_player": next_player,
        "next_player_name": game_state["players"][str(next_player)],
    })


@app.route("/end", methods=["POST"])
def end_game():
    game_state["started"] = False
    return jsonify({
        "ok": True,
        "game_over": True,
        "scores": game_state["scores"],
        "players": game_state["players"],
        "player_words": game_state["player_words"],
    })
@app.route("/reaction")
def reaction():
    return render_template("reaction.html")


@app.route("/math")
def math_game():
    return render_template("math.html")


@app.route("/dino")
def dino_game():
    return render_template("dino.html")

@app.route("/boss")
def boss_game():
    return render_template("boss.html")

@app.route("/dave")
def dave_game():
    return render_template("dave.html")


@app.route("/pigs")
def pigs_game():
    return render_template("pigs.html")


if __name__ == "__main__":
    app.run(debug=True)
