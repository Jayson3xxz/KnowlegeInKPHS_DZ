from .model import *
from rdflib.plugins.sparql import prepareUpdate
from functools import lru_cache
import operator

ops = {
    "<": operator.lt,
    ">": operator.gt,
    ">=": operator.ge,
    "<=": operator.le,
    "=": operator.eq,
}


@lru_cache(maxsize=256)
def parse(q):
    """Разбираем только локальные продукции с одним субъектом и одним выводом."""
    update = prepareUpdate(q, initNs={"e": E})
    m = re.fullmatch(
        r'INSERT\s*\{\s*\?x e:(\w+) "(\w+)"\s*\}\s*WHERE\s*\{\s*\?x a e:f_Run \. (.+)\}',
        " ".join(q.split()),
    )
    check(m, "Шаблон INSERT / WHERE нарушен")
    p, v, body = m.groups()
    terms = []
    var = {}
    while body.strip():
        m = re.match(r'\s*\?x e:(\w+) ("\w+"|\d+|\?\w+)\s*\.', body)
        if m:
            k, a = m.groups()
            if a.startswith("?"):
                var[a] = E[k]
            else:
                terms.append((E[k], "=", L(int(a)) if a.isdigit() else L(a[1:-1])))
        else:
            m = re.match(
                r"\s*FILTER\(\s*(\?\w+)\s*([<>]=?|=)\s*(\?\w+|\d+(?:\.\d+)?)\s*\)", body
            )
            check(m, "Нужен шаблон условия из карточки")
            a, o, b = m.groups()
            terms.append(
                (var.pop(a), o, var.pop(b) if b.startswith("?") else L(Decimal(b)))
            )
        body = body[m.end() :]
    check(terms and not var, "Неполное условие")
    return E[p], L(v), terms, update


def catalog(r, f):
    out = []
    for u in r.subjects(T, E.Rule):
        p, v, terms, q = parse(str(r.value(u, E.updateText)))
        for k in [p] + [z for row in terms for z in row if isinstance(z, URIRef)]:
            check((k, RDFS.domain, frame(E.Run)) in f, "Неизвестный слот " + key(k))
        check(not f.value(p, E.mode), "Нельзя выводить исходный слот")
        out.append((-int(r.value(u, E.priority)), key(u), p, v, terms, q))
    return sorted(out)


def test(a, o, b):
    return a != None and b != None and ops[o](a.toPython(), b.toPython())


def forward(g, x, rules):
    log = []
    proof = {}
    while True:
        agenda = []
        for pr, i, p, v, terms, q in rules:
            if g.value(x, p) != None:
                continue
            facts = []
            ok = True
            for k, o, y in terms:
                a = g.value(x, k)
                b = g.value(x, y) if isinstance(y, URIRef) else y
                facts.append(f"{key(k)}={a} {o} {b}")
                if not test(a, o, b):
                    ok = False
            if ok:
                agenda.append((i, p, v, q, facts, -pr))
        if not agenda:
            break
        i, p, v, q, facts, _ = agenda[0]
        g.update(q, initBindings={"x": x})
        check(g.value(x, p) == v, "SPARQL Update не подтвердил вывод " + i)
        proof[key(p)] = i
        log.append(
            dict(
                rule=i,
                agenda=[a[0] + "(" + str(a[-1]) + ")" for a in agenda],
                facts=facts,
                result=key(p) + "=" + str(v),
            )
        )
    return proof, log


def backward(g, x, rules, slot, value):
    lines = []
    questions = []
    active = set()

    def prove(p, v, depth):
        lines.append("  " * depth + key(p) + " = " + str(v))
        if p in active:
            return False
        actual = g.value(x, p)
        if actual != None:
            lines.append("  " * depth + "факт " + str(actual))
            return actual == v
        options = [row for row in rules if row[2] == p]
        if not options:
            questions.append(key(p))
            return False
        active.add(p)
        for _, i, _, result, terms, q in options:
            lines.append("  " * depth + i + " → " + str(result))
            ok = True
            for k, o, b in terms:
                if o == "=" and isinstance(b, L):
                    ok = prove(k, b, depth + 1)
                else:
                    a = g.value(x, k)
                    y = g.value(x, b) if isinstance(b, URIRef) else b
                    lines.append("  " * (depth + 1) + f"{key(k)}={a} {o} {y}")
                    if a == None:
                        questions.append(key(k))
                    if y == None:
                        questions.append(key(b))
                    ok = test(a, o, y)
                if not ok:
                    break
            if ok:
                active.remove(p)
                lines.append("  " * depth + "выбрано " + i)
                return result == v
        active.remove(p)
        return False

    ok = prove(E[slot], L(value), 0)
    return dict(
        answer=(
            "Нужны данные" if questions else "Подтверждено" if ok else "Не подтверждено"
        ),
        trace=lines,
        ask=questions[:1],
    )
