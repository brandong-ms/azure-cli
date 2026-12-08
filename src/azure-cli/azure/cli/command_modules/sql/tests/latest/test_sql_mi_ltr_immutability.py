# --------------------------------------------------------------------------------------------
# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License. See License.txt in the project root for license information.
# --------------------------------------------------------------------------------------------

import unittest
from unittest import mock

from knack.util import CLIError

from azure.cli.command_modules.sql import custom

LOCATION_ID = ('/subscriptions/sub/providers/Microsoft.Sql/locations/eastus'
               '/longTermRetentionManagedInstances/mi/longTermRetentionDatabases/db'
               '/longTermRetentionManagedInstanceBackups/guid;123;Hot')
RG_ID = LOCATION_ID.replace('/subscriptions/sub/', '/subscriptions/sub/resourceGroups/rg/')


class SqlMiLtrImmutabilityUnitTests(unittest.TestCase):

    def _set_policy(self, **kwargs):
        client = mock.MagicMock()
        custom.update_long_term_retention_mi(
            client, 'db', 'mi', 'rg', weekly_retention='P1W', **kwargs)
        return client.begin_create_or_update.call_args

    def test_mode_requires_immutability_enabled(self):
        for value in (None, 'Disabled', 'false'):
            with self.assertRaises(CLIError):
                self._set_policy(time_based_immutability=value, time_based_immutability_mode='Unlocked', yes=True)

    def test_mode_check_is_case_insensitive(self):
        call = self._set_policy(time_based_immutability='ENABLED', time_based_immutability_mode='Locked', yes=True)
        self.assertIsNotNone(call)

    def test_bool_values_are_mapped(self):
        call = self._set_policy(time_based_immutability='true', yes=True)
        self.assertEqual(call.kwargs['parameters']['time_based_immutability'], 'Enabled')
        call = self._set_policy(time_based_immutability='false')
        self.assertEqual(call.kwargs['parameters']['time_based_immutability'], 'Disabled')

    def test_resolve_backup_id_location_scoped(self):
        result = custom._resolve_mi_ltr_backup(None, None, None, None, LOCATION_ID, None)
        self.assertEqual(result, ('eastus', 'mi', 'db', 'guid;123;Hot', None))

    def test_resolve_backup_id_resource_group_scoped(self):
        result = custom._resolve_mi_ltr_backup(None, None, None, None, RG_ID, None)
        self.assertEqual(result, ('eastus', 'mi', 'db', 'guid;123;Hot', 'rg'))

    def test_resolve_requires_identity(self):
        with self.assertRaises(CLIError):
            custom._resolve_mi_ltr_backup('eastus', None, None, None, None, None)

    def test_action_routes_by_resource_group(self):
        action = mock.MagicMock()
        client = mock.MagicMock()
        cmd = mock.MagicMock()
        custom._run_mi_ltr_backup_action(cmd, client, action, 'eastus', 'mi', 'db', 'b', None, None)
        self.assertNotIn('resource_group', action.return_value.call_args.kwargs['command_args'])
        client.get.assert_called_once()

        custom._run_mi_ltr_backup_action(cmd, client, action, 'eastus', 'mi', 'db', 'b', None, 'rg')
        self.assertEqual(action.return_value.call_args.kwargs['command_args']['resource_group'], 'rg')
        client.get_by_resource_group.assert_called_once()


if __name__ == '__main__':
    unittest.main()
