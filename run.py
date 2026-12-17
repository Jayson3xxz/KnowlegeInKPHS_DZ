from flask import Flask, request, jsonify
from kbapp.store import *

app = Flask(__name__, static_folder="web")
db = None


@app.get("/")
def home():
    return app.send_static_file("index.html")


def state(b):
    s, f, r, c = b.s, b.f, b.r, b.c
    nodes = {
        key(x): dict(
            name=val(s, x, B),
            group=val(s, x, E.group),
            definition=val(s, x, E.definition),
            parent=val(s, x, E.isA),
            instance=val(s, x, E.example),
            created=val(f, frame(x), E.created),
            author=val(f, frame(x), E.author),
        )
        for x in s.subjects(T, E.Concept)
    }
    rel = {
        key(p): [
            val(s, p, B),
            val(s, p, E.inverse),
            list(map(str, s.objects(p, E.domainGroup))),
            list(map(str, s.objects(p, E.rangeGroup))),
        ]
        for p in s.subjects(T, E.Relation)
    }
    rules = {
        key(x): [
            val(r, x, E.priority),
            val(r, x, E.source),
            val(r, x, E.updateText),
            val(r, x, E.scope),
            val(r, x, E.pre),
            val(r, x, E.post),
        ]
        for x in r.subjects(T, E.Rule)
    }
    scenes = {
        key(x): [
            val(c, x, B),
            val(c, x, E.pre),
            val(c, x, E.operation),
            val(c, x, E.result),
            sorted(map(key, c.objects(x, E.nextScene))),
        ]
        for x in c.subjects(T, E.Scene)
    }
    errors = (
        inspect_net(s)
        + ["Нет фрейма " + x for x in nodes if "f_" + x not in b.cards]
        + ["Нет вершины " + x for x in b.cards if x[2:] not in nodes]
        + ["Нет нормы " + i for i, v in rules.items() if v[1] not in nodes]
    )
    fe = [
        [key(a)[2:], "AKO" if p == A else "тип" if p == T else key(p), key(y)[2:]]
        for a, p, y in f
        if key(a) in b.cards and key(y) in b.cards
    ]
    return dict(
        nodes=nodes,
        rel=rel,
        edges=[list(map(key, t)) for t in edges(s)],
        fe=sorted(fe),
        cards=b.cards,
        types=b.types,
        rules=rules,
        logs=b.logs,
        last=b.last,
        errors=errors,
        scenes=scenes,
        z=b.scene(),
    )


@app.post("/api")
def api():
    global db
    if not request.is_json:
        return "", 415
    a = request.json
    op = a["op"]
    try:
        if db is None:
            db = Store()
        if op in ["DFS", "BFS"]:
            return jsonify(search(db.s, E[a["id"]], E[a["target"]], op))
        if op == "query":
            q = a["query"]
            check(
                re.match(r"(?i)^SELECT\s", q.strip())
                and not re.search(r"(?i)service|from|\\", q),
                "Только локальный SELECT",
            )
            g = db.s if a["net"] else db.work
            res = g.query(q, initNs={"e": E, "rdfs": RDFS})
            return jsonify(
                [list(map(str, res.vars))] + [list(map(key, row)) for row in res]
            )
        if op == "back":
            return jsonify(
                backward(
                    db.base,
                    frame(E[a["id"]]),
                    catalog(db.r, db.f),
                    a["slot"],
                    a["value"],
                )
            )
        if op != "state":
            out = db.change(a)
            if out:
                return jsonify(out)
        return jsonify(state(db))
    except Exception as e:
        db = None
        return jsonify(error=str(e) or type(e).__name__)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, threaded=False)
