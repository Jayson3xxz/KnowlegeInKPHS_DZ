from .rules import *
from pyshacl import validate
import json, uuid

ROOT = Path(__file__).resolve().parents[1] / "kb"


def val(g, x, p):
    return key(g.value(x, p)) if g.value(x, p) != None else ""


def triples(ds):
    return {
        f"{key(a)} {key(p)} {key(b)}"
        for a, p, b, g in ds.quads((None, None, None, None))
        if p not in [E.history, E.audit]
    }


class Store:
    def __init__(self, root=ROOT):
        self.path = root / "current.trig"
        self.ds = Dataset()
        self.ds.bind("e", E)
        if self.path.exists():
            self.ds.parse(self.path, format="trig")
        else:
            for file in (root / "seed").glob("*.ttl"):
                self.ds.graph(E[file.stem]).parse(file, format="ttl")
        self.s, self.f, self.h, self.r, self.c, self.d = [
            self.ds.graph(E[n])
            for n in "net frames shapes rules scenes derived".split()
        ]
        self.events = []
        self.last = json.loads(val(self.c, E.session, E.audit) or "{}")
        self.rebuild()

    def schema(self, x):
        f, h = self.f, self.h
        cls = x if (x, T, OWL.Class) in f else f.value(x, T)
        anc = list(chain(f, cls, A))
        out = {}
        for v in sorted(h.subjects(T, SH.PropertyShape)):
            if h.value(v, SH.targetClass) not in anc:
                continue
            p = h.value(v, SH.path)
            mode = val(f, p, E.mode)
            owner = next(
                (
                    a
                    for a in [x] + anc
                    if f.value(a, p) != None and (a == x or mode in "SO")
                ),
                None,
            )
            out[key(p)] = dict(
                name=val(f, p, B),
                mode=mode,
                required=int(h.value(v, SH.minCount)),
                minimum=val(h, v, SH.minInclusive),
                maximum=val(h, v, SH.maxInclusive),
                type=key(f.value(p, RDFS.range)).split("#")[-1],
                origin=key(owner) if owner else "",
                value=val(f, owner, p) if owner else "",
                demon=val(f, p, E.onAdded) or val(f, p, E.ifNeeded),
            )
        return out

    def rebuild(self):
        f = self.f
        g = Graph()
        g += f
        self.types = {}
        self.cards = {}
        self.logs = {}
        self.proofs = {}
        for x in sorted(f.subjects(E.concept, None)):
            card = self.schema(x)
            self.cards[key(x)] = card
            if (x, T, OWL.Class) in f:
                continue
            anc = list(chain(f, f.value(x, T), A))
            self.types[key(x)] = list(map(key, anc))
            for a in anc:
                g.add((x, T, a))
            for k, row in card.items():
                if row["origin"]:
                    g.add((x, E[k], f.value(E[row["origin"]], E[k])))
        ok, _, msg = validate(g, shacl_graph=self.h)
        check(ok, msg)
        self.base = g
        self.work = Graph()
        self.work += g
        self.d.remove((None, None, None))
        rules = catalog(self.r, f)
        for x in sorted(g.subjects(T, frame(E.Run))):
            proof, log = forward(self.work, x, rules)
            self.logs[key(x)] = log
            self.proofs[key(x)] = proof
            for k, i in proof.items():
                self.d.add((x, E[k], self.work.value(x, E[k])))
                self.d.add((x, E["by_" + k], E[i]))

    def invoke(self, x, p, event):
        f = self.f
        proc = val(f, p, event)
        if not proc:
            return

        def refresh():
            f.remove((x, E.margin, None))
            return "сброс кэша и повторный вывод"

        def detach():
            f.remove((x, E.margin, None))
            return "сняты зависимости " + key(p)

        def margin():
            if f.value(x, E.margin) == None:
                f.add(
                    (
                        x,
                        E.margin,
                        L(
                            self.base.value(x, E.threshold).toPython()
                            - self.base.value(x, E.psi).toPython()
                        ),
                    )
                )
            return val(f, x, E.margin)

        self.events.append(
            {E.onAdded: "IF-ADDED", E.onRemoved: "IF-REMOVED", E.ifNeeded: "IF-NEEDED"}[
                event
            ]
            + " "
            + key(p)
            + " → "
            + {"refresh": refresh, "detach": detach, "margin": margin}[proc]()
        )

    def write(self, x, values):
        f = self.f
        schema = self.schema(x)
        for k, v in values.items():
            row = schema[k]
            p = E[k]
            check(
                row["mode"] != "S" and not f.value(p, E.ifNeeded),
                "Слот только для чтения",
            )
            if (x, T, OWL.Class) in f:
                check(row["mode"] == "O", "Допустим только O")
            if f.value(x, p) != None:
                f.remove((x, p, None))
                self.invoke(x, p, E.onRemoved)
            if v != "":
                ty = f.value(p, RDFS.range)
                data = (
                    L(int(v))
                    if ty == XSD.integer
                    else L(Decimal(str(v))) if ty == XSD.decimal else E[v]
                )
                f.add((x, p, data))
                self.invoke(x, p, E.onAdded)
            if (x, T, OWL.Class) in f:
                for ins, anc in self.types.items():
                    if key(x) in anc:
                        f.remove((E[ins], E.margin, None))
        stamp(f, x)

    def connect(self, a, p, b):
        s, f = self.s, self.f
        check(
            (p, T, E.Relation) in s and (a, p, b) not in s,
            "Связь неизвестна или уже существует",
        )
        check(p != E.example, "Для экземпляра используйте форму фрейма")
        s.add((a, p, b))
        if p == E.isA:
            check(
                all(
                    (frame(x), T, OWL.Class) in f
                    or (frame(x), E.concept, None) not in f
                    for x in (a, b)
                ),
                "Требуются классы",
            )
        if all((frame(z), E.concept, z) in f for z in (a, b)):
            f.add((frame(a), A if p == E.isA else p, frame(b)))

    def scene(self):
        c = self.c
        j = c.value(E.session, E.active)
        if not j:
            return {}
        u = c.value(j, E.current)
        x = c.value(j, E.subjectRun)
        p = c.value(u, E.result) if u else None
        options = list(c.objects(u, E.nextScene)) if u else []
        result = val(self.work, x, p) if p else ""
        nxt = (
            options[0]
            if len(options) == 1
            else next((a for a in options if key(a) == "s" + result), None)
        )
        return dict(
            id=key(j),
            run=key(x),
            current=key(u) if u else "",
            next=key(nxt) if nxt else "",
            slot=key(p),
            value=result,
            rule=self.proofs[key(x)].get(key(p), "диалог"),
            history=json.loads(val(c, j, E.history) or "[]"),
        )

    def step(self, a):
        c = self.c
        offset = len(self.events)
        z = self.scene()
        check(z and z["current"], "Сначала запустите сценарий")
        j = E[z["id"]]
        u = E[z["current"]]
        x = E[z["run"]]
        if z["slot"] == "force":
            check(a.get("answer") in ("0", "1"), "Уточните ручной запрос")
            self.write(x, {"force": a["answer"]})
            self.rebuild()
            z = self.scene()
        check(
            z["value"] and (z["next"] or not list(c.objects(u, E.nextScene))),
            "Нет результата. Проверьте слоты опыта и правила",
        )
        c.set((j, E[z["slot"]], self.work.value(x, E[z["slot"]])))
        self.invoke(x, E[z["slot"]], E.onAdded) if z["slot"] != "force" else None
        z["history"].append(
            [
                key(u),
                z["slot"] + "=" + z["value"],
                z["rule"],
                z["next"] or "Конец",
                ", ".join(self.events[offset:]) or "—",
            ]
        )
        c.set((j, E.history, L(json.dumps(z["history"], ensure_ascii=False))))
        c.remove((j, E.current, None))
        if z["next"]:
            c.add((j, E.current, E[z["next"]]))

    def change(self, a):
        s, f, r, c = self.s, self.f, self.r, self.c
        op = a["op"]
        x = E[a.get("id", "")]
        old = triples(self.ds)
        before = set(triples_graph(self.d))
        prev = self.scene()
        self.events = []
        note = ""
        if op in ["node", "class", "instance", "mirror"]:
            par = E[a.get("parent", "")]
            v = frame(x)
            inst = op == "instance"
            if op != "mirror":
                check(
                    re.fullmatch("[A-Za-z][A-Za-z0-9_]*", key(x))
                    and not any((x, None, None) in g for g in [s, f, r, c])
                    and a["name"].strip(),
                    "Нужны уникальный ID латиницей и название",
                )
                group = a.get("group") if op == "node" else val(s, par, E.group)
                node(s, x, a["name"], group, a.get("definition") or a["name"])
            if op == "node":
                self.connect(x, E[a["rel"]], par)
                note = "Создать фрейм для " + key(x) + "?"
            else:
                if op == "mirror":
                    check(
                        (x, T, E.Concept) in s and not (v, E.concept, x) in f,
                        "Проверьте вершину",
                    )
                    par = s.value(x, E.isA)
                if par:
                    check((frame(par), T, OWL.Class) in f, "Нужен родительский класс")
                mirror(s, f, x, par, inst)
                if op != "mirror":
                    s.add((x, E.example if inst else E.isA, par))
                for b, p, d in edges(s):
                    if (
                        x in (b, d)
                        and p != E.example
                        and all((frame(y), E.concept, y) in f for y in (b, d))
                    ):
                        f.add((frame(b), A if p == E.isA else p, frame(d)))
                if a.get("child"):
                    child = E[a["child"]]
                    check((child, E.isA, par) in s, "Нужен прямой потомок")
                    s.set((child, E.isA, x))
                    f.set((frame(child), A, v))
                    stamp(f, frame(child))
                    f.remove((None, E.margin, None))
                self.write(v, a.get("values", {}))
        elif op == "link":
            self.connect(x, E[a["rel"]], E[a["parent"]])
        elif op == "edit":
            self.write(
                frame(x),
                {k: v for k, v in a["values"].items() if v != val(f, frame(x), E[k])},
            )
        elif op == "need":
            self.invoke(frame(x), E.margin, E.ifNeeded)
        elif op == "delete":
            v = frame(x)
            check(
                not (None, A, v) in f
                and not (None, T, v) in f
                and not (None, E.source, x) in r
                and not (None, E.concept, x) in c
                and not (None, E.subjectRun, v) in c
                and not (None, RDFS.range, v) in f,
                "Защищённая зависимость класса, правила или прогона",
            )
            refs = [
                key(b) + " " + key(p)
                for g, y in [(s, x), (f, v)]
                for b, p in g.subject_predicates(y)
            ]
            refs += list(self.proofs.get(key(v), {}))
            if not a.get("confirm"):
                return {
                    "confirm": "IF-REMOVED · Удалить со связями и выводами? "
                    + ", ".join(refs)
                }
            for p in list(f.predicates(v)):
                self.invoke(v, p, E.onRemoved)
            self.events.append(
                "IF-REMOVED → удалены ссылки и выводы " + ", ".join(refs)
            )
            for g, y in [(s, x), (f, v)]:
                g.remove((y, None, None))
                g.remove((None, None, y))
        elif op == "rule":
            check(
                re.fullmatch("R[0-9]+", key(x))
                and val(s, E[a["source"]], E.group) == "Нормы",
                "Нужны R и номер, источник из норм",
            )
            p = parse(a["query"])[0]
            conf = [i for _, i, k, *_ in catalog(r, f) if p == k and i != key(x)]
            if conf and not a.get("confirm"):
                return {
                    "confirm": "Конфликт за "
                    + key(p)
                    + " с "
                    + ", ".join(conf)
                    + ". Применить приоритет "
                    + str(a["priority"])
                    + "?"
                }
            named(r, x, E.Rule, key(x))
            for k, v in dict(
                source=E[a["source"]],
                scope=frame(E.Run),
                pre=L("Тип Run"),
                post=L("Запись в трассу"),
                priority=L(int(a["priority"])),
                updateText=L(a["query"]),
            ).items():
                r.set((x, E[k], v))
            note = "Конкуренты " + ", ".join(conf)
        elif op == "start":
            check(key(frame(x)) in self.logs, "Выберите опыт")
            j = E["run_" + uuid.uuid4().hex[:8]]
            named(c, j, E.Scenario, "Прогон")
            c.set((E.session, E.active, j))
            c.add((j, E.subjectRun, frame(x)))
            c.add((j, E.current, c.value(E.Control, E.first)))
            c.add((j, E.concept, E.Monitor))
        elif op == "reset":
            c.remove((E.session, E.active, None))
        elif op in ["step", "finish"]:
            self.step(a)
            while op == "finish" and self.scene()["current"]:
                self.step(a)
        else:
            check(op == "infer", "Команда неизвестна")
        errors = [e for e in inspect_net(s) if not e.startswith("Изолирован")]
        check(not errors, ", ".join(errors))
        self.rebuild()
        after = set(triples_graph(self.d))
        z = self.scene()
        new = triples(self.ds)
        self.last = dict(
            op=op,
            id=key(x),
            note=note,
            added=sorted(new - old),
            removed=sorted(old - new),
            plus=sorted(after - before),
            minus=sorted(before - after),
            events=self.events,
            branch=" → ".join([prev.get("next") or "—", z.get("next") or "—"]),
            types=self.types,
        )
        c.set((E.session, E.audit, L(json.dumps(self.last, ensure_ascii=False))))
        uid = E["change_" + uuid.uuid4().hex]
        c.add(
            (
                uid,
                E.audit,
                L(
                    json.dumps(
                        [datetime.now(timezone.utc).isoformat(), self.last, self.logs],
                        ensure_ascii=False,
                    )
                ),
            )
        )
        tmp = self.path.with_suffix(".tmp")
        self.ds.serialize(tmp, format="trig")
        tmp.replace(self.path)


def triples_graph(g):
    return [f"{key(x)} {key(p)} {key(v)}" for x, p, v in g]
