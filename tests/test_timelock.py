import unittest

class MockTimelock:
    GRACE_PERIOD = 14 * 24 * 3600
    MAXIMUM_DELAY = 30 * 24 * 3600

    def __init__(self, admin, delay):
        self.admin = admin
        self.delay = delay
        self.queued_transactions = {}

    def queue_transaction(self, sender, target, value, data, eta, current_time):
        assert sender == self.admin, "Timelock: caller is not admin"
        assert eta >= current_time + self.delay, "Timelock: eta too early"
        tx_hash = hash((target, value, data, eta))
        self.queued_transactions[tx_hash] = True
        return tx_hash

    def cancel_transaction(self, sender, target, value, data, eta):
        assert sender == self.admin, "Timelock: caller is not admin"
        tx_hash = hash((target, value, data, eta))
        assert self.queued_transactions.get(tx_hash, False), "Timelock: transaction not queued"
        self.queued_transactions[tx_hash] = False

    def execute_transaction(self, sender, target, value, data, eta, current_time):
        assert sender == self.admin, "Timelock: caller is not admin"
        tx_hash = hash((target, value, data, eta))
        assert self.queued_transactions.get(tx_hash, False), "Timelock: transaction not queued"
        assert current_time >= eta, "Timelock: transaction hasn't surpassed time lock"
        assert current_time <= eta + self.GRACE_PERIOD, "Timelock: tx stale"
        self.queued_transactions[tx_hash] = False
        return True

class TestTimelockLogic(unittest.TestCase):
    def setUp(self):
        self.admin = "0xAdmin"
        self.timelock = MockTimelock(self.admin, 86400 * 2) # 2 days delay

    def test_execution_within_window(self):
        current_time = 1000000
        eta = current_time + 86400 * 2
        tx_hash = self.timelock.queue_transaction(self.admin, "0xTarget", 0, b"", eta, current_time)
        
        # Execute within window (eta + 5 days)
        exec_time = eta + 86400 * 5
        result = self.timelock.execute_transaction(self.admin, "0xTarget", 0, b"", eta, exec_time)
        self.assertTrue(result)

    def test_execution_after_grace_period(self):
        current_time = 1000000
        eta = current_time + 86400 * 2
        tx_hash = self.timelock.queue_transaction(self.admin, "0xTarget", 0, b"", eta, current_time)
        
        # Execute after grace period (eta + 15 days)
        exec_time = eta + self.timelock.GRACE_PERIOD + 1
        with self.assertRaises(AssertionError) as ctx:
            self.timelock.execute_transaction(self.admin, "0xTarget", 0, b"", eta, exec_time)
        self.assertIn("tx stale", str(ctx.exception))

    def test_admin_cancellation(self):
        current_time = 1000000
        eta = current_time + 86400 * 2
        tx_hash = self.timelock.queue_transaction(self.admin, "0xTarget", 0, b"", eta, current_time)
        
        self.timelock.cancel_transaction(self.admin, "0xTarget", 0, b"", eta)
        
        with self.assertRaises(AssertionError) as ctx:
            self.timelock.execute_transaction(self.admin, "0xTarget", 0, b"", eta, eta)
        self.assertIn("transaction not queued", str(ctx.exception))

if __name__ == '__main__':
    unittest.main()
