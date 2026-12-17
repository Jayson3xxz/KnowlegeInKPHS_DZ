from kbapp.store import *
import unittest, tempfile, shutil


class Demo(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        shutil.copytree(ROOT / "seed", self.root / "seed")
        self.b = Store(self.root)

    def do(self, op, id="Base", **kw):
        return self.b.change(dict(op=op, id=id, **kw))

    def result(self, v):
        self.assertEqual(val(self.b.work, E.f_Base, E.action), v)

    def test_network(self):
        self.assertFalse(inspect_net(self.b.s))
        for m in ["BFS", "DFS"]:
            o, p = search(self.b.s, E.Analyst, E.Train, m)
            self.assertEqual(p[-1], "Train")
        self.do(
            "node", "Pilot", name="Пилот", group="Данные", rel="isA", parent="Trial"
        )
        self.do("mirror", "Pilot")
        self.do(
            "instance",
            "Pilot1",
            parent="Pilot",
            name="Пилот 1",
            values=dict(psi="0.8", weights="1", force="0", aligned="1", batch="f_Now"),
        )
        self.assertEqual(self.b.proofs["f_Pilot1"]["action"], "R13")
        self.assertTrue(self.do("delete", "Pilot1")["confirm"])
        self.do("delete", "Pilot1", confirm=True)
        self.assertNotIn("f_Pilot1", self.b.cards)

    def test_scenario(self):
        self.do("start")
        for i in range(3):
            self.do("step", answer="0")
        self.assertEqual(self.b.scene()["next"], "sKeep")
        self.do("edit", values={"psi": "0.80"})
        self.assertEqual(self.b.scene()["next"], "sTrain")
        self.do("edit", values={"aligned": "0"})
        self.assertEqual(self.b.scene()["next"], "sStop")
        self.do("finish")
        self.assertEqual(len(Store(self.root).scene()["history"]), 6)

    def test_conflict(self):
        self.result("Keep")
        self.do("edit", values={"force": "1"})
        self.result("Train")
        self.assertEqual(self.b.proofs["f_Base"]["action"], "R15")
        self.do("edit", values={"weights": "0"})
        self.assertEqual(self.b.proofs["f_Base"]["action"], "R16")

    def test_rule(self):
        a = dict(
            query='INSERT { ?x e:action "Stop" } WHERE { ?x a e:f_Run . ?x e:psi ?a . FILTER(?a > 0.55) }',
            source="Limit",
            priority=110,
        )
        self.assertIn("confirm", self.do("rule", "R26", **a))
        self.do("rule", "R26", confirm=True, **a)
        self.result("Stop")

    def test_shacl(self):
        self.do("need")
        self.assertEqual(Decimal(val(self.b.f, E.f_Base, E.margin)), Decimal("0.24"))
        with self.assertRaisesRegex(ValueError, "MinInclusive"):
            self.do("edit", values={"psi": "-1"})
        self.assertEqual(
            Decimal(val(Store(self.root).f, E.f_Base, E.psi)), Decimal("0.56")
        )

    def test_inheritance(self):
        self.do("class", "Mid", name="Промежуточный опыт", parent="Run", child="Trial")
        self.do("edit", "Mid", values={"threshold": "0.5"})
        self.result("Train")
        self.assertIn("f_Mid", self.b.types["f_Base"])

    def test_backward(self):
        self.do("edit", values={"match": ""})
        self.assertEqual(
            backward(
                self.b.base, E.f_Base, catalog(self.b.r, self.b.f), "report", "compare"
            )["ask"],
            ["match"],
        )

    def test_cycle(self):
        with self.assertRaisesRegex(ValueError, "Цикл"):
            self.do("link", "Data", rel="isA", parent="Trial")

    def test_dictionary(self):
        with self.assertRaisesRegex(ValueError, "Неверная группа"):
            self.do("link", "Engineer", rel="does", parent="Weights")

    def test_missing_batch(self):
        with self.assertRaisesRegex(ValueError, "MinCount"):
            self.do(
                "instance",
                "Blank",
                name="Без выборки",
                parent="Trial",
                values=dict(psi="0.5", weights="1", force="0", aligned="1"),
            )

    def test_rule_references(self):
        q = 'INSERT { ?x e:action "Train" } WHERE { ?x a e:f_Run . ?x e:unknown 1 . }'
        with self.assertRaisesRegex(ValueError, "Неизвестный слот"):
            self.do("rule", "R26", query=q, priority=45, source="Limit", confirm=True)

    def test_sparql(self):
        matches = list(
            self.b.work.query(
                "SELECT ?x WHERE { ?x a e:f_Run . ?x e:action 'Train' . }",
                initNs={"e": E},
            )
        )
        self.assertEqual(matches, [(E.f_Shift,)])
        self.assertEqual(
            len(
                list(
                    self.b.s.query(
                        "SELECT ?x ?y ?z WHERE { ?x e:does ?y . ?y e:makes ?z . }",
                        initNs={"e": E},
                    )
                )
            ),
            3,
        )
