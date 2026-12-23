from pathlib import Path
import unittest


class NativeDashboardSessionLifecycleTests(unittest.TestCase):
    """Guard the production host against dropping the broker's in-memory session."""

    @classmethod
    def setUpClass(cls):
        cls.source = (
            Path(__file__).resolve().parents[1]
            / "macos"
            / "DashboardHostPrototype"
            / "DashboardHost.swift"
        ).read_text(encoding="utf-8")

    def test_dashboard_bridge_retains_the_connection_that_created_the_session(self):
        start = self.source.index("func setDashboardSessionID(")
        end = self.source.index("\n    func establishTestSession", start)
        setter = self.source[start:end]

        self.assertIn("connection: NSXPCConnection", setter)
        self.assertIn("brokerConnection = connection", setter)
        self.assertNotIn("NSXPCConnection(", setter)
        self.assertNotIn("connection.resume()", setter)

    def test_production_handshake_does_not_close_the_session_connection(self):
        start = self.source.index("private func startDashboardBackend(")
        end = self.source.index("\n    private func launchDashboardProcess(", start)
        production = self.source[start:end]

        success = production.index("bridge.setDashboardSessionID(sessionID, connection: connection)")
        self.assertIn(
            "proxy.beginDashboardSession(sessionID: sessionID)",
            production,
        )
        launch = production.index("self.launchDashboardProcess(", success)
        self.assertNotIn(
            "connection.invalidate()",
            production[success:launch],
            "The successful handshake must retain its connection until bridge startup.",
        )
        self.assertIn(
            "connection.invalidate()",
            production[:success],
            "Failure paths must still invalidate abandoned connections.",
        )

    def test_test_and_production_paths_share_connection_retention(self):
        start = self.source.index("func establishTestSession(")
        end = self.source.index("\n    init(", start)
        test_path = self.source[start:end]
        self.assertIn(
            "self.setDashboardSessionID(sessionID, connection: connection)",
            test_path,
        )

        start = self.source.index("private func startDashboardBackend(")
        end = self.source.index("\n    private func launchDashboardProcess(", start)
        production_path = self.source[start:end]
        self.assertIn(
            "bridge.setDashboardSessionID(sessionID, connection: connection)",
            production_path,
        )


if __name__ == "__main__":
    unittest.main()
