import unittest
from scripts.camara.discovery import reconcile_catalog


class MaintenanceLineageTests(unittest.TestCase):
    def test_current_successors_cover_maintenance_only_umbrella_repositories(self):
        moved = {
            "DeviceStatus": {
                "connected-network-type": "ConnectedNetworkType",
                "connected-network-type-subscriptions": "ConnectedNetworkType",
                "device-reachability-status": "DeviceReachabilityStatus",
                "device-reachability-status-subscriptions": "DeviceReachabilityStatus",
                "device-roaming-status": "DeviceRoamingStatus",
                "device-roaming-status-subscriptions": "DeviceRoamingStatus",
            },
            "KnowYourCustomer": {
                "kyc-age-verification": "KnowYourCustomerAgeVerification",
                "kyc-fill-in": "KnowYourCustomerFill-in",
                "kyc-match": "KnowYourCustomerMatch",
            },
        }
        official = {"apis": {repo: list(apis) for repo, apis in moved.items()}}
        selected = [
            {"repository": target, "api": api}
            for apis in moved.values()
            for api, target in apis.items()
        ]
        missing, resolved = reconcile_catalog(official, selected, set(moved))
        self.assertEqual(missing, [])
        self.assertEqual(len(resolved), 9)
        self.assertTrue(all("blob/" in r["evidence_url"] for r in resolved))
        missing, _ = reconcile_catalog(official, selected[1:], set(moved))
        self.assertTrue(missing)
