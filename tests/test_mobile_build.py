"""Tests for WhiskerMobile SvelteKit 5 + Capacitor build and Android SAF / offline SQLite WAL queue contracts."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MOBILE_DIR = REPO_ROOT / "mobile"
PACKAGE_JSON = MOBILE_DIR / "package.json"
CAPACITOR_CONFIG = MOBILE_DIR / "capacitor.config.ts"
STORAGE_BRIDGE_TS = MOBILE_DIR / "src" / "lib" / "plugins" / "storage-bridge.ts"
STORAGE_BRIDGE_JAVA = (
    MOBILE_DIR
    / "android"
    / "app"
    / "src"
    / "main"
    / "java"
    / "top"
    / "lyra_on"
    / "whisker"
    / "mobile"
    / "plugins"
    / "StorageBridgePlugin.java"
)
OFFLINE_WAL_TS = MOBILE_DIR / "src" / "lib" / "sync" / "offline-wal.ts"
WAL_BRIDGE_JAVA = (
    MOBILE_DIR
    / "android"
    / "app"
    / "src"
    / "main"
    / "java"
    / "top"
    / "lyra_on"
    / "whisker"
    / "mobile"
    / "plugins"
    / "WalBridgePlugin.java"
)
ANDROID_MANIFEST = (
    MOBILE_DIR / "android" / "app" / "src" / "main" / "AndroidManifest.xml"
)
BUILD_DIR = MOBILE_DIR / "build"


def test_package_json_sveltekit_5_and_capacitor_declared() -> None:
    """Verifies SvelteKit 5 and Capacitor core/cli/android are declared in mobile/package.json."""
    assert PACKAGE_JSON.is_file(), f"Missing package.json at {PACKAGE_JSON}"
    pkg = json.loads(PACKAGE_JSON.read_text(encoding="utf-8"))

    assert pkg.get("name") == "whisker-mobile"

    dev_deps = pkg.get("devDependencies", {})
    deps = pkg.get("dependencies", {})

    # 1. SvelteKit 5 checks
    assert "svelte" in dev_deps, "svelte not in devDependencies"
    svelte_version = dev_deps["svelte"]
    assert svelte_version.startswith(
        ("^5", "5")
    ), f"Expected Svelte 5, found {svelte_version}"

    assert "@sveltejs/kit" in dev_deps, "@sveltejs/kit not in devDependencies"
    assert (
        "@sveltejs/adapter-static" in dev_deps
    ), "@sveltejs/adapter-static not in devDependencies"

    # 2. Capacitor core, cli, android checks
    assert "@capacitor/core" in deps, "@capacitor/core not in dependencies"
    assert "@capacitor/android" in deps, "@capacitor/android not in dependencies"
    assert "@capacitor/cli" in dev_deps, "@capacitor/cli not in devDependencies"


def test_node_modules_installed_packages() -> None:
    """Verifies SvelteKit 5 and Capacitor packages are installed in mobile/node_modules."""
    node_modules = MOBILE_DIR / "node_modules"
    assert node_modules.is_dir(), f"node_modules not found at {node_modules}"

    svelte_pkg = node_modules / "svelte" / "package.json"
    assert svelte_pkg.is_file(), "svelte not installed in node_modules"
    svelte_meta = json.loads(svelte_pkg.read_text(encoding="utf-8"))
    assert svelte_meta.get("version", "").startswith(
        "5."
    ), f"Installed Svelte is not v5: {svelte_meta.get('version')}"

    assert (
        node_modules / "@sveltejs" / "kit" / "package.json"
    ).is_file(), "@sveltejs/kit not installed in node_modules"
    assert (
        node_modules / "@capacitor" / "core" / "package.json"
    ).is_file(), "@capacitor/core not installed in node_modules"
    assert (
        node_modules / "@capacitor" / "android" / "package.json"
    ).is_file(), "@capacitor/android not installed in node_modules"
    assert (
        node_modules / "@capacitor" / "cli" / "package.json"
    ).is_file(), "@capacitor/cli not installed in node_modules"


def test_capacitor_configuration() -> None:
    """Verifies capacitor.config.ts declares appId top.lyra_on.whisker.mobile, webDir build, and android config."""
    assert (
        CAPACITOR_CONFIG.is_file()
    ), f"Missing capacitor.config.ts at {CAPACITOR_CONFIG}"
    content = CAPACITOR_CONFIG.read_text(encoding="utf-8")

    # appId top.lyra_on.whisker.mobile
    assert re.search(
        r"appId:\s*['\"]top\.lyra_on\.whisker\.mobile['\"]", content
    ), "Missing or invalid appId in capacitor.config.ts"

    # webDir build
    assert re.search(
        r"webDir:\s*['\"]build['\"]", content
    ), "Missing or invalid webDir in capacitor.config.ts"

    # appName WhiskerMobile
    assert re.search(
        r"appName:\s*['\"]WhiskerMobile['\"]", content
    ), "Missing or invalid appName in capacitor.config.ts"

    # android configuration section
    assert (
        "android:" in content
    ), "Missing android config section in capacitor.config.ts"
    assert (
        "allowMixedContent: true" in content
    ), "Missing allowMixedContent in android config"
    assert "captureInput: true" in content, "Missing captureInput in android config"

    # android manifest package check
    assert (
        ANDROID_MANIFEST.is_file()
    ), f"Missing AndroidManifest.xml at {ANDROID_MANIFEST}"
    manifest_content = ANDROID_MANIFEST.read_text(encoding="utf-8")
    assert (
        'package="top.lyra_on.whisker.mobile"' in manifest_content
    ), "AndroidManifest package mismatch with capacitor appId"
    assert (
        "android.permission.MANAGE_EXTERNAL_STORAGE" in manifest_content
    ), "AndroidManifest missing MANAGE_EXTERNAL_STORAGE permission"


def test_storage_bridge_saf_contract() -> None:
    """Verifies storage-bridge.ts declares StorageBridge plugin, SAF methods, and FileEntry types."""
    assert (
        STORAGE_BRIDGE_TS.is_file()
    ), f"Missing storage-bridge.ts at {STORAGE_BRIDGE_TS}"
    content = STORAGE_BRIDGE_TS.read_text(encoding="utf-8")

    # StorageBridge plugin registration
    assert re.search(
        r"registerPlugin<StorageBridgePlugin>\(\s*['\"]StorageBridge['\"]", content
    ), "StorageBridge plugin registration missing in storage-bridge.ts"

    # SAF methods declared on StorageBridgePlugin interface
    required_methods = [
        "listSystems",
        "readFile",
        "writeFile",
        "deleteFile",
        "stat",
        "openPdf",
        "playAudio",
        "createDirectory",
        "getSystemsOverview",
    ]
    for method in required_methods:
        pattern = rf"{method}\s*\("
        assert re.search(
            pattern, content
        ), f"Method '{method}' missing from StorageBridgePlugin interface in storage-bridge.ts"

    # FileEntry interface declaration and required attributes
    assert (
        "export interface FileEntry" in content
    ), "FileEntry interface declaration missing in storage-bridge.ts"
    required_file_entry_fields = [
        "name: string",
        "path: string",
        "isDirectory: boolean",
        "size: number",
        "lastModified: number",
        "category: 'notes' | 'coursework' | 'music' | 'system' | 'other'",
    ]
    for field in required_file_entry_fields:
        assert (
            field in content
        ), f"Field '{field}' missing from FileEntry interface in storage-bridge.ts"

    # Metadata fields for Music and Coursework
    metadata_fields = [
        "trackArtist",
        "trackAlbum",
        "playCount",
        "isLiked",
        "sponsorBlockClean",
        "courseCode",
        "thesisFlag",
        "biberVerified",
        "latexCompiled",
    ]
    for meta in metadata_fields:
        assert (
            meta in content
        ), f"Metadata field '{meta}' missing from FileEntry interface in storage-bridge.ts"


def test_native_android_storage_bridge_parity() -> None:
    """Verifies Android native Java StorageBridgePlugin implements all SAF methods."""
    assert (
        STORAGE_BRIDGE_JAVA.is_file()
    ), f"Missing StorageBridgePlugin.java at {STORAGE_BRIDGE_JAVA}"
    java_content = STORAGE_BRIDGE_JAVA.read_text(encoding="utf-8")

    assert (
        '@CapacitorPlugin(name = "StorageBridge")' in java_content
    ), "CapacitorPlugin name StorageBridge annotation missing in StorageBridgePlugin.java"

    saf_methods = [
        "listSystems",
        "readFile",
        "writeFile",
        "deleteFile",
        "stat",
        "openPdf",
        "playAudio",
        "createDirectory",
        "getSystemsOverview",
    ]
    for method in saf_methods:
        pattern = rf"public\s+void\s+{method}\s*\(\s*PluginCall\s+call\s*\)"
        assert re.search(
            pattern, java_content
        ), f"Java method {method}(PluginCall call) missing in StorageBridgePlugin.java"


def test_offline_wal_queue_contract() -> None:
    """Verifies offline-wal.ts implements SQLite WAL storage queue with required mutation types and client node P01.21.205."""
    assert OFFLINE_WAL_TS.is_file(), f"Missing offline-wal.ts at {OFFLINE_WAL_TS}"
    content = OFFLINE_WAL_TS.read_text(encoding="utf-8")

    # Mutation types
    required_mutations = [
        "task_status",
        "note_upsert",
        "triage_action",
        "file_edit",
        "music_like",
        "music_dislike",
        "coursework_triage",
    ]
    assert (
        "export type MutationType =" in content
    ), "MutationType type definition missing in offline-wal.ts"
    for mutation in required_mutations:
        assert (
            f"'{mutation}'" in content
        ), f"Mutation type '{mutation}' missing from offline-wal.ts"

    # Client node P01.21.205
    assert re.search(
        r"CLIENT_NODE\s*=\s*['\"]P01\.21\.205['\"]", content
    ), "CLIENT_NODE 'P01.21.205' constant missing in offline-wal.ts"

    # WalBridgePlugin interface and OfflineWAL class
    assert (
        "export interface WalBridgePlugin" in content
    ), "WalBridgePlugin interface missing in offline-wal.ts"
    assert "class OfflineWAL" in content, "OfflineWAL class missing in offline-wal.ts"

    queue_methods = [
        "enqueue",
        "getPendingMutations",
        "getAllMutations",
        "drainQueue",
        "clearSynced",
    ]
    for m in queue_methods:
        pattern = rf"(async\s+)?{m}\s*\("
        assert re.search(pattern, content), f"Method '{m}' missing in OfflineWAL class"

    # Backends supported
    assert (
        "'native-sqlite-wal'" in content
    ), "native-sqlite-wal backend missing in offline-wal.ts"
    assert "'indexeddb'" in content, "indexeddb backend missing in offline-wal.ts"


def test_native_android_wal_bridge_parity() -> None:
    """Verifies Android native Java WalBridgePlugin implements SQLite WAL queue with P01.21.205 client node."""
    assert (
        WAL_BRIDGE_JAVA.is_file()
    ), f"Missing WalBridgePlugin.java at {WAL_BRIDGE_JAVA}"
    java_content = WAL_BRIDGE_JAVA.read_text(encoding="utf-8")

    assert (
        '@CapacitorPlugin(name = "WalBridge")' in java_content
    ), "CapacitorPlugin name WalBridge annotation missing in WalBridgePlugin.java"
    assert (
        "enableWriteAheadLogging()" in java_content
    ), "SQLite WAL mode not enabled in WalBridgePlugin.java"
    assert (
        '"P01.21.205"' in java_content
    ), "Client node 'P01.21.205' missing in WalBridgePlugin.java"

    wal_methods = [
        "getWalStatus",
        "enqueue",
        "getPendingMutations",
        "getAllMutations",
        "markSynced",
        "clearSynced",
        "drainQueue",
    ]
    for method in wal_methods:
        pattern = rf"public\s+void\s+{method}\s*\(\s*PluginCall\s+call\s*\)"
        assert re.search(
            pattern, java_content
        ), f"Java method {method}(PluginCall call) missing in WalBridgePlugin.java"


def test_sveltekit_static_build_artifacts() -> None:
    """Verifies SvelteKit static build artifact check: verifies mobile/build/ directory exists or can be built via npm run build."""
    index_html = BUILD_DIR / "index.html"
    if not index_html.is_file():
        result = subprocess.run(
            ["npm", "run", "build"],
            cwd=str(MOBILE_DIR),
            capture_output=True,
            text=True,
            check=True,
            timeout=120,
        )
        assert result.returncode == 0, f"npm run build failed: {result.stderr}"

    assert BUILD_DIR.is_dir(), f"Build directory {BUILD_DIR} does not exist"
    assert index_html.is_file(), f"Build output index.html not found in {BUILD_DIR}"
    assert (
        index_html.stat().st_size > 0
    ), f"Build output index.html in {BUILD_DIR} is empty"

    # Check that app assets exist
    app_assets_dir = BUILD_DIR / "_app"
    assert app_assets_dir.is_dir(), f"Missing _app assets directory in {BUILD_DIR}"

    # Check prerendered routes
    for route in ["storage", "hibi", "triage"]:
        route_index = BUILD_DIR / route / "index.html"
        assert (
            route_index.is_file()
        ), f"Prerendered route index {route_index} not found in {BUILD_DIR}"
        assert (
            route_index.stat().st_size > 0
        ), f"Prerendered route index {route_index} is empty"


def test_sveltekit_build_command_execution() -> None:
    """Explicitly executes npm run build to verify reproducible static compilation with zero errors."""
    result = subprocess.run(
        ["npm", "run", "build"],
        cwd=str(MOBILE_DIR),
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert (
        result.returncode == 0
    ), f"npm run build failed with exit code {result.returncode}:\n{result.stderr}"
    assert (
        'Wrote site to "build"' in result.stdout or "built in" in result.stdout
    ), "Unexpected build output from adapter-static"
