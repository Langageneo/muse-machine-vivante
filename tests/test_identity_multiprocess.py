"""Test multiprocessus identity (adapté de test_multiprocess.py 0.8).

Deux processus spawn écrivent chacun 20 événements dans la même base ;
les révisions doivent rester contiguës et la chaîne valide. Le worker est
au niveau module pour être importable par spawn.
"""
import multiprocessing as mp
import tempfile
import unittest
from pathlib import Path

from engines.identity.identity_evolution import IdentityEvolutionEngine


def _writer(database_path, worker_id, start_event, result_queue):
    engine = None
    count = 0
    try:
        engine = IdentityEvolutionEngine(database_path)
        if not start_event.wait(15):
            raise TimeoutError("Start signal not received")
        for index in range(20):
            engine.record_event(
                "multiprocess-test", "WRITE",
                {"worker": worker_id, "index": index})
            count += 1
        result_queue.put((worker_id, "SUCCESS", count))
    except Exception as exc:  # remonté au parent via la queue
        result_queue.put((worker_id, "ERROR", repr(exc), count))
        raise
    finally:
        if engine is not None:
            engine.close()


class IdentityMultiprocessTests(unittest.TestCase):
    def test_two_spawn_writers_keep_chain_contiguous(self):
        context = mp.get_context("spawn")
        with tempfile.TemporaryDirectory() as directory:
            database_path = str(Path(directory) / "multiprocess.sqlite")
            with IdentityEvolutionEngine(database_path) as engine:
                engine.create_instance("multiprocess-test", "test-model")

            start_event = context.Event()
            result_queue = context.Queue()
            processes = [
                context.Process(target=_writer,
                                args=(database_path, worker_id,
                                      start_event, result_queue))
                for worker_id in (1, 2)
            ]
            for process in processes:
                process.start()
            start_event.set()
            for process in processes:
                process.join(30)
            timed_out = [p for p in processes if p.is_alive()]
            for process in timed_out:
                process.terminate()
                process.join()
            self.assertEqual(timed_out, [])
            self.assertEqual([p.exitcode for p in processes], [0, 0])

            worker_results = sorted(result_queue.get(timeout=5)
                                    for _ in processes)
            self.assertEqual(worker_results,
                             [(1, "SUCCESS", 20), (2, "SUCCESS", 20)])

            with IdentityEvolutionEngine(database_path) as verifier:
                history = verifier.get_history("multiprocess-test")
                self.assertEqual(len(history), 41)
                self.assertEqual([e.revision for e in history],
                                 list(range(1, 42)))
                self.assertTrue(verifier.verify_chain("multiprocess-test"))


if __name__ == "__main__":
    unittest.main()
