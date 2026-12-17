from rdflib import (
    Graph,
    Dataset,
    Namespace,
    Literal as L,
    URIRef,
    RDF,
    RDFS,
    OWL,
    XSD,
    SH,
)
from datetime import datetime, timezone
from collections import deque, Counter
from pathlib import Path
from decimal import Decimal
import re

E = Namespace("urn:psi:")
T = RDF.type
A = RDFS.subClassOf
B = RDFS.label


def key(u):
    return str(u).removeprefix(str(E))


def frame(u):
    return E["f_" + key(u)]


def stamp(g, u):
    if g.value(u, E.created) == None:
        g.add((u, E.created, L(datetime.now(timezone.utc))))
    g.set((u, E.author, L("А. О. Сорокин")))


def named(g, u, t, name):
    g.add((u, T, t))
    g.set((u, B, L(name, lang="ru")))
    stamp(g, u)


def check(test, msg):
    if not test:
        raise ValueError(msg)


def node(s, u, name, group, definition):
    named(s, u, E.Concept, name)
    s.add((u, E.group, L(group)))
    s.add((u, E.definition, L(definition)))


def mirror(s, f, u, parent=None, instance=False):
    v = frame(u)
    named(f, v, frame(parent) if instance else OWL.Class, str(s.value(u, B)))
    f.add((v, E.concept, u))
    if parent and not instance:
        f.add((v, A, frame(parent)))


def edges(s):
    return sorted(
        (a, r, b) for r in s.subjects(T, E.Relation) for a, b in s.subject_objects(r)
    )


def chain(g, x, p):
    while x:
        yield x
        x = g.value(x, p)


def inspect_net(s):
    issues = []
    nodes = set(s.subjects(T, E.Concept))
    connected = set()
    for a, r, b in edges(s):
        connected.update([a, b])
        for x, p in [(a, E.domainGroup), (b, E.rangeGroup)]:
            if s.value(x, E.group) not in list(s.objects(r, p)):
                issues.append("Неверная группа " + key(x) + " / " + key(r))
        if r == E.isA and s.value(a, E.group) != s.value(b, E.group):
            issues.append("AKO между группами")
    for x in nodes:
        if any((y, E.isA, x) in s for y in s.transitive_objects(x, E.isA)):
            issues.append("Цикл " + key(x))
        if len(list(s.objects(x, E.isA))) > 1:
            issues.append("Два родителя " + key(x))
    for name, n in Counter(
        str(s.value(x, B)).strip().casefold() for x in nodes
    ).items():
        if n > 1:
            issues.append("Дубликат " + name)
    return issues + ["Изолирован " + key(x) for x in nodes - connected]


def search(s, start, end, mode):
    adj = {}
    for a, r, b in edges(s):
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)
    todo = deque([[start]])
    seen = set()
    order = []
    while todo:
        path = todo.popleft() if mode == "BFS" else todo.pop()
        x = path[-1]
        if x in seen:
            continue
        order.append(key(x))
        seen.add(x)
        if x == end:
            return order, list(map(key, path))
        for y in sorted(adj.get(x, set()) - seen, reverse=mode == "DFS"):
            todo.append(path + [y])
    return order, []
