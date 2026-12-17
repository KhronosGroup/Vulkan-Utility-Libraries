#!/usr/bin/python3
#
# Copyright (C) 2026-2026 Valve Corporation
# Copyright (c) 2026-2026 LunarG, Inc.
#
# Licensed under the Apache License, Version 2.0 (the "License")
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
# Authors:
# - Christophe Riccio <christophe@lunarg.com>
#
# SPDX-License-Identifier: Apache-2.0

"""
Validate a JSON file against a JSON schema.

    validate_json_schema.py <instance> <schema> [build_dir] [--output <path>]

With --output, the instance is written to <path> with its top-level
"schema_validated" value set to true when the validation ran and passed, and to
false when the jsonschema module is missing. A layer manifest written this way
lets tools such as Vulkan Configurator skip validating it when loading it.
When the validation fails, <path> is removed.
"""

import glob
import json
import os
import sys

def import_jsonschema(build_dir):
    try:
        import jsonschema
        return jsonschema
    except ImportError:
        # Check python-venv created by CMake build
        for p in glob.glob(os.path.join(build_dir, "python-venv", "*", "*", "site-packages")) + \
                 glob.glob(os.path.join(build_dir, "python-venv", "Lib", "site-packages")):
            sys.path.insert(0, p)
        try:
            import jsonschema
            return jsonschema
        except ImportError:
            return None

def set_schema_validated(instance, validated):
    if not isinstance(instance, dict):
        return instance

    # Keep "schema_validated" right after "file_format_version" when it's added
    result = {}
    for key, value in instance.items():
        if key == "schema_validated":
            continue
        result[key] = value
        if key == "file_format_version":
            result["schema_validated"] = validated
    result["schema_validated"] = validated
    return result

def write_output(output_path, instance):
    text = json.dumps(instance, indent=4, ensure_ascii=False) + "\n"

    # Only write the output when it changes, to avoid triggering rebuilds
    try:
        with open(output_path, "r", encoding="utf-8", newline="") as f_out:
            if f_out.read() == text:
                return
    except FileNotFoundError:
        pass

    output_dir = os.path.dirname(output_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    with open(output_path, "w", encoding="utf-8", newline="\n") as f_out:
        f_out.write(text)

def remove_output(output_path):
    # A file that failed validation must never stay marked as validated
    if output_path:
        try:
            os.remove(output_path)
        except FileNotFoundError:
            pass

def extract_output_option(argv):
    # Only "--output <path>" and "--output=<path>" are taken out of the arguments: the other arguments are
    # handled as they were before --output was added, so the existing command lines behave the same
    args = []
    output_path = None
    i = 0
    while i < len(argv):
        if argv[i] == "--output":
            if i + 1 >= len(argv):
                print("ERROR: --output requires a path.")
                sys.exit(1)
            output_path = argv[i + 1]
            i += 2
        elif argv[i].startswith("--output="):
            output_path = argv[i][len("--output="):]
            i += 1
        else:
            args.append(argv[i])
            i += 1
    return args, output_path

def main():
    args, output_path = extract_output_option(sys.argv[1:])
    if len(args) < 2:
        sys.exit(1)

    instance_path = args[0]
    schema_path = args[1]
    build_dir = args[2] if len(args) > 2 else ""

    jsonschema = import_jsonschema(build_dir)
    if jsonschema is None:
        print("WARNING: jsonschema module not found; skipping validation.")
        if output_path:
            try:
                with open(instance_path, "r", encoding="utf-8") as f_inst:
                    instance = json.load(f_inst)
            except Exception as e:
                print(f"ERROR: Failed to read '{instance_path}':\n{e}")
                remove_output(output_path)
                sys.exit(1)
            write_output(output_path, set_schema_validated(instance, False))
        sys.exit(0)

    try:
        with open(instance_path, "r", encoding="utf-8") as f_inst, \
             open(schema_path, "r", encoding="utf-8") as f_sch:
            instance = json.load(f_inst)
            jsonschema.validate(instance=instance, schema=json.load(f_sch))
    except Exception as e:
        print(f"ERROR: JSON validation failed for '{instance_path}':\n{e}")
        remove_output(output_path)
        sys.exit(1)

    if output_path:
        write_output(output_path, set_schema_validated(instance, True))

if __name__ == "__main__":
    main()
