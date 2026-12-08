# --------------------------------------------------------------------------------------------
# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License. See License.txt in the project root for license information.
# --------------------------------------------------------------------------------------------

"""Managed Instance long term retention backup immutability actions.

The azure-mgmt-sql SDK does not expose the managed instance backup immutability actions, so they are
issued as long running POST requests, in the same way as the generated AAZ commands.
"""

from azure.cli.core.aaz import (
    AAZCommand, AAZHttpOperation, AAZResourceGroupNameArg, AAZStrArg, has_value, register_callback)

API_VERSION = "2026-08-01-preview"

_BACKUP_PATH = ("/providers/Microsoft.Sql/locations/{locationName}"
                "/longTermRetentionManagedInstances/{managedInstanceName}"
                "/longTermRetentionDatabases/{databaseName}"
                "/longTermRetentionManagedInstanceBackups/{backupName}/")
_SUBSCRIPTION_PATH = "/subscriptions/{subscriptionId}"
_RESOURCE_GROUP_PATH = "/subscriptions/{subscriptionId}/resourceGroups/{resourceGroupName}"


class _BackupActionOperation(AAZHttpOperation):
    CLIENT_TYPE = "MgmtClient"
    action = None
    scope_path = _SUBSCRIPTION_PATH

    def __call__(self, *args, **kwargs):
        request = self.make_request()
        session = self.client.send_request(request=request, stream=False, **kwargs)
        if session.http_response.status_code in [200, 202]:
            return self.client.build_lro_polling(
                self.ctx.args.no_wait,
                session,
                self.on_200,
                self.on_error,
                lro_options={"final-state-via": "location"},
                path_format_arguments=self.url_parameters,
            )
        return self.on_error(session.http_response)

    @property
    def url(self):
        return self.client.format_url(self.scope_path + _BACKUP_PATH + self.action, **self.url_parameters)

    @property
    def method(self):
        return "POST"

    @property
    def error_format(self):
        return "MgmtErrorFormat"

    @property
    def url_parameters(self):
        args = self.ctx.args
        parameters = {
            **self.serialize_url_param("locationName", args.location_name, required=True),
            **self.serialize_url_param("managedInstanceName", args.managed_instance_name, required=True),
            **self.serialize_url_param("databaseName", args.database_name, required=True),
            **self.serialize_url_param("backupName", args.backup_name, required=True),
            **self.serialize_url_param("subscriptionId", self.ctx.subscription_id, required=True),
        }
        if self.scope_path == _RESOURCE_GROUP_PATH:
            parameters.update(self.serialize_url_param("resourceGroupName", args.resource_group, required=True))
        return parameters

    @property
    def query_parameters(self):
        return {**self.serialize_query_param("api-version", API_VERSION, required=True)}

    @property
    def header_parameters(self):
        return {**self.serialize_header_param("Accept", "application/json")}

    def on_200(self, session):
        pass


class _BackupAction(AAZCommand):
    AZ_SUPPORT_NO_WAIT = True
    action = None
    _args_schema = None

    def _handler(self, command_args):
        super()._handler(command_args)
        return self.build_lro_poller(self._execute_operations, self._output)

    @classmethod
    def _build_arguments_schema(cls, *args, **kwargs):
        if cls._args_schema is not None:
            return cls._args_schema
        cls._args_schema = super()._build_arguments_schema(*args, **kwargs)
        schema = cls._args_schema
        schema.location_name = AAZStrArg(options=["--location-name"], required=True)
        schema.managed_instance_name = AAZStrArg(options=["--managed-instance-name"], required=True)
        schema.database_name = AAZStrArg(options=["--database-name"], required=True)
        schema.backup_name = AAZStrArg(options=["--backup-name"], required=True)
        schema.resource_group = AAZResourceGroupNameArg()
        return cls._args_schema

    def _execute_operations(self):
        if has_value(self.ctx.args.resource_group):
            yield type(self).ResourceGroupOperation(ctx=self.ctx)()
        else:
            yield type(self).SubscriptionOperation(ctx=self.ctx)()

    @register_callback
    def pre_operations(self):
        pass

    @register_callback
    def post_operations(self):
        pass

    def _output(self, *_args, **_kwargs):
        return None


def _build_action(name, action_name):
    class _Subscription(_BackupActionOperation):
        action = action_name

    class _ResourceGroup(_BackupActionOperation):
        action = action_name
        scope_path = _RESOURCE_GROUP_PATH

    return type(name, (_BackupAction,), {
        "action": action_name,
        "SubscriptionOperation": _Subscription,
        "ResourceGroupOperation": _ResourceGroup,
    })


LockTimeBasedImmutability = _build_action("LockTimeBasedImmutability", "lockTimeBasedImmutability")
RemoveTimeBasedImmutability = _build_action("RemoveTimeBasedImmutability", "removeTimeBasedImmutability")
SetLegalHoldImmutability = _build_action("SetLegalHoldImmutability", "setLegalHoldImmutability")
RemoveLegalHoldImmutability = _build_action("RemoveLegalHoldImmutability", "removeLegalHoldImmutability")
