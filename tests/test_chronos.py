import tempfile, unittest
from pathlib import Path
from engines.chronos.chronos import Event, Journal, SQLiteJournal, state, context, ts, VERSION

def T(h,d=17): return f"2026-12-{d:02d}T{h}:00Z"
def E(i,kind,at,data=None,rec=None,nature="observed"): return Event(i,kind,at,rec or at,"test",data or {},nature)
def scenario1():
    j=Journal()
    for e in [E("e1","rule",T("08:00"),{"text":"aucun envoi sans validation humaine"}),E("e2","commitment",T("08:00"),{"key":"envoi_devis","due":T("17:00")}),E("e3","fact",T("08:30"),{"key":"tarif","valid_to":T("09:00",18)}),E("e4","artifact",T("09:00"),{"key":"devis","uses":["tarif"]}),E("e5","stop",T("09:00"))]: j.append(e)
    return j
def txt(j,n): return "\n".join(state(j,n)["consequences"])

class TestsChronosV02(unittest.TestCase):
    def test_version(self): self.assertEqual(VERSION,"0.2")
    def test_scenario1(self):
        s=txt(scenario1(),T("09:00",19))
        for x in ["48 h depuis","tarif depuis 24 h","envoi_devis depuis 40 h","À RÉVISER : devis","NON VÉRIFIÉ : devis"]: self.assertIn(x,s)
    def test_urgent_sans_expiration(self):
        s=txt(scenario1(),T("10:00")); self.assertIn("URGENT",s); self.assertNotIn("EXPIRÉ",s); self.assertNotIn("À RÉVISER",s)
    def test_arrivee_tardive(self):
        j=scenario1(); j.append(E("late","done",T("12:00"),{"key":"envoi_devis"},rec=T("10:00",19)))
        self.assertIn("ÉCHÉANCE PASSÉE",txt(j,T("09:00",19))); self.assertNotIn("ÉCHÉANCE PASSÉE",txt(j,T("11:00",19)))
    def test_correction_fact(self):
        j=scenario1(); j.append(E("c","fact",T("09:30"),{"key":"tarif","valid_to":T("09:00",25)})); self.assertIn("À RÉVISER : devis",txt(j,T("10:00")))
    def test_chaine(self):
        j=scenario1(); j.append(E("a","artifact",T("09:00"),{"key":"contrat","uses":["devis"]})); self.assertIn("À RÉVISER : contrat",txt(j,T("09:00",19)))
    def test_prediction_future(self):
        j=scenario1(); j.append(E("p","done",T("12:00"),{"key":"envoi_devis"},rec=T("09:00"),nature="predicted")); self.assertIn("ÉCHÉANCE PASSÉE",txt(j,T("09:00",19)))
    def test_futur_non_predictif_refuse(self):
        with self.assertRaises(ValueError): E("p","done",T("12:00"),{"key":"x"},rec=T("09:00"))
    def test_immutabilite_profonde(self):
        p={"key":"x","meta":{"tags":["a"]}}; e=E("f","fact",T("08:00"),p); p["meta"]["tags"].append("b")
        self.assertEqual(list(e.data["meta"]["tags"]),["a"])
        with self.assertRaises(TypeError): e.data["key"]="y"
        with self.assertRaises(AttributeError): e.data["meta"]["tags"].append("c")
    def test_type_inconnu_refuse(self):
        with self.assertRaises(ValueError): E("x","magic",T("08:00"))
    def test_fuseau_requis(self):
        with self.assertRaises(ValueError): ts("2026-12-17T09:00:00")
    def test_sqlite_reouverture(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"chronos.db"
            with SQLiteJournal(path) as j:
                for e in scenario1().all_events(): j.append(e)
            with SQLiteJournal(path) as j:
                self.assertEqual(len(j.all_events()),5); self.assertIn("ÉCHÉANCE PASSÉE",txt(j,T("09:00",19)))
    def test_sqlite_idempotence_conflit(self):
        with tempfile.TemporaryDirectory() as d:
            with SQLiteJournal(Path(d)/"events.db") as j:
                e=E("same","stop",T("09:00")); j.append(e); j.append(e); self.assertEqual(len(j.all_events()),1)
                with self.assertRaises(ValueError): j.append(E("same","start",T("09:00")))
    def test_sqlite_connaissance_tardive(self):
        with tempfile.TemporaryDirectory() as d:
            with SQLiteJournal(Path(d)/"events.db") as j:
                j.append(E("late","done",T("08:00"),{"key":"x"},rec=T("10:00")))
                self.assertEqual(j.known_at(ts(T("09:00"))),[]); self.assertEqual(len(j.known_at(ts(T("11:00")))),1)
    def test_validation_artifact_invalidee(self):
        j=Journal(); j.append(E("f1","fact",T("08:00"),{"key":"tarif","value":10})); j.append(E("a1","artifact",T("08:01"),{"key":"devis","uses":["tarif"]})); j.append(E("v1","verified",T("08:02"),{"key":"devis"})); j.append(E("f2","fact",T("08:03"),{"key":"tarif","value":12}))
        s=state(j,T("09:00")); self.assertIn("devis",s["stale_artifacts"]); self.assertIn("NON VÉRIFIÉ : devis.",s["consequences"])
    def test_context(self):
        j=scenario1(); n=T("09:00",19); self.assertTrue(context(j,n,True).startswith(context(j,n,False)))

if __name__=="__main__": unittest.main(verbosity=2)
