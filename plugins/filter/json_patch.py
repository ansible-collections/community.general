# Copyright (c) Stanislav Meduna (@numo68)
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import typing as t
from json import loads

from ansible.errors import AnsibleFilterError

from ansible_collections.community.general.plugins.plugin_utils._tags import remove_all_tags
from ansible_collections.community.general.plugins.plugin_utils._typecheck import filter_type_checking

if t.TYPE_CHECKING:
    from collections.abc import Callable

JSONPATCH_IMPORT_ERROR: ImportError | None
try:
    import jsonpatch
except ImportError as exc:
    HAS_LIB = False
    JSONPATCH_IMPORT_ERROR = exc
else:
    HAS_LIB = True
    JSONPATCH_IMPORT_ERROR = None

OPERATIONS_AVAILABLE = ["add", "copy", "move", "remove", "replace", "test"]
OPERATIONS_NEEDING_FROM = ["copy", "move"]
OPERATIONS_NEEDING_VALUE = ["add", "replace", "test"]


FromExtra = t.TypedDict("FromExtra", {"from": t.NotRequired[str]})


class FilterModule:
    """Filter plugin."""

    def check_json_object(
        self, filter_name: str, object_name: str, inp: str | list | dict | bytes | bytearray
    ) -> t.Any:
        if isinstance(inp, (str, bytes, bytearray)):
            try:
                return loads(inp)
            except Exception as e:
                raise AnsibleFilterError(f"{filter_name}: could not decode JSON from {object_name}: {e}") from e
        return remove_all_tags(inp)

    def check_patch_arguments(self, filter_name: str, args: dict):
        if "op" not in args or not isinstance(args["op"], str):
            raise AnsibleFilterError(f"{filter_name}: 'op' argument is not a string")

        if args["op"] not in OPERATIONS_AVAILABLE:
            raise AnsibleFilterError(f"{filter_name}: unsupported 'op' argument: {args['op']}")

        if "path" not in args or not isinstance(args["path"], str):
            raise AnsibleFilterError(f"{filter_name}: 'path' argument is not a string")

        ret_args: dict[str, t.Any] = { "op": args["op"], "path": args["path"] }

        if args["op"] in OPERATIONS_NEEDING_FROM:
            if "from" not in args:
                raise AnsibleFilterError(f"{filter_name}: 'from' argument missing for '{args['op']}' operation")
            if not isinstance(args["from"], str):
                raise AnsibleFilterError(f"{filter_name}: 'from' argument is not a string")
            ret_args["from"] = args["from"]

        if args["op"] in OPERATIONS_NEEDING_VALUE:
            if "value" not in args:
                raise AnsibleFilterError(f"{filter_name}: 'value' argument missing for '{args['op']}' operation")
            ret_args["value"] = remove_all_tags(args["value"])

        return ret_args

    @filter_type_checking()
    def json_patch(
        self,
        inp: str | list | dict | bytes | bytearray,
        op: str,
        path: str,
        value: t.Any = None,
        *,
        fail_test: bool = False,
        # We cannot use 'from' directly, since it's a Python keyword
        **kwargs: t.Unpack[FromExtra],
    ) -> t.Any:
        if not HAS_LIB:
            raise AnsibleFilterError(
                "You need to install 'jsonpatch' package prior to running 'json_patch' filter"
            ) from JSONPATCH_IMPORT_ERROR

        args: dict[str, t.Any] = {"op": op, "path": path}

        if op in OPERATIONS_NEEDING_VALUE:
            args["value"] = value
        from_arg = kwargs.get("from")
        if op in OPERATIONS_NEEDING_FROM and from_arg is not None:
            args["from"] = from_arg

        inp = self.check_json_object("json_patch", "input", inp)
        args = self.check_patch_arguments("json_patch", args)

        result = None

        try:
            result = jsonpatch.apply_patch(inp, [args])
        except jsonpatch.JsonPatchTestFailed as e:
            if fail_test:
                raise AnsibleFilterError(f"json_patch: test operation failed: {e}") from e
            else:
                pass
        except Exception as e:
            raise AnsibleFilterError(f"json_patch: patch failed: {e}") from e

        return result

    @filter_type_checking()
    def json_patch_recipe(
        self,
        inp: str | list | dict | bytes | bytearray,
        operations: list,
        /,
        fail_test: bool = False,
    ) -> t.Any:
        if not HAS_LIB:
            raise AnsibleFilterError(
                "You need to install 'jsonpatch' package prior to running 'json_patch_recipe' filter"
            ) from JSONPATCH_IMPORT_ERROR

        result = None

        inp = self.check_json_object("json_patch_recipe", "input", inp)
        args = [self.check_patch_arguments("json_patch_recipe", op) for op in operations]

        try:
            result = jsonpatch.apply_patch(inp, args)
        except jsonpatch.JsonPatchTestFailed as e:
            if fail_test:
                raise AnsibleFilterError(f"json_patch_recipe: test operation failed: {e}") from e
            else:
                pass
        except Exception as e:
            raise AnsibleFilterError(f"json_patch_recipe: patch failed: {e}") from e

        return result

    @filter_type_checking()
    def json_diff(
        self,
        inp: str | list | dict | bytes | bytearray,
        target: str | list | dict | bytes | bytearray,
    ) -> list:
        if not HAS_LIB:
            raise AnsibleFilterError(
                "You need to install 'jsonpatch' package prior to running 'json_diff' filter"
            ) from JSONPATCH_IMPORT_ERROR

        inp = self.check_json_object("json_diff", "input", inp)
        target = self.check_json_object("json_diff", "target", target)

        try:
            result = list(jsonpatch.make_patch(inp, target))
        except Exception as e:
            raise AnsibleFilterError(f"JSON diff failed: {e}") from e

        return result

    def filters(self) -> dict[str, Callable[..., t.Any]]:
        """Map filter plugin names to their functions.

        Returns:
            dict: The filter plugin functions.
        """
        return {
            "json_patch": self.json_patch,
            "json_patch_recipe": self.json_patch_recipe,
            "json_diff": self.json_diff,
        }
