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
        client = mock.MagicMock()
        location_client = mock.MagicMock()
        cmd = mock.MagicMock()
        target = 'azure.cli.command_modules.sql.custom.get_sql_managed_instance_long_term_retention_backups_operations'
        with mock.patch(target, return_value=location_client):
            result = custom._run_mi_ltr_backup_action(
                cmd, client, 'lock_time_based_immutability', 'eastus', 'mi', 'db', 'b', None, None)
            location_client.begin_lock_time_based_immutability.assert_called_once_with(
                location_name='eastus', managed_instance_name='mi', database_name='db', backup_name='b')
            client.begin_lock_time_based_immutability_by_resource_group.assert_not_called()
            self.assertIs(result, location_client.begin_lock_time_based_immutability.return_value.result.return_value)

            location_client.reset_mock()
            custom._run_mi_ltr_backup_action(
                cmd, client, 'set_legal_hold_immutability', 'eastus', 'mi', 'db', 'b', None, 'rg')
            client.begin_set_legal_hold_immutability_by_resource_group.assert_called_once_with(
                resource_group_name='rg', location_name='eastus', managed_instance_name='mi',
                database_name='db', backup_name='b')
            location_client.begin_set_legal_hold_immutability.assert_not_called()


if __name__ == '__main__':
    unittest.main()
