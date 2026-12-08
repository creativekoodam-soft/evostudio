#!/usr/bin/env python3
"""
EvoTrap — Evostudio Non-Destructive Copy-on-Export Full-File AES-256-GCM Locker (DCP + KDM)
Protects physical SSD/HDD hand-offs and deliverable exports without EVER modifying the studio's original master folder.
1. Source Master Folder is treated as strictly READ-ONLY.
2. Full-file AES-256-GCM encryption with 20-character KDM keys (EVO-XXXX-XXXX-XXXX-XXXX).
3. 256-bit AES key derived via PBKDF2-HMAC-SHA256 (100,000 iterations + 16-byte salt).
4. Client decrypts in Chrome/Edge or via CLI once 90% balance is settled.
"""

import argparse
import base64
import ctypes
import ctypes.util
import hashlib
import json
import os
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from typing import Dict, List, Optional, Tuple

DEFAULT_SERVER = "http://127.0.0.1:4173"
MANIFEST_FILENAME = ".evotrap_manifest.json"
README_FILENAME = "README_EVOTRAP.txt"
EVOTRAP_PUBLIC_UNLOCK_URL = "https://evostudio.onrender.com/evotrap.html"
PBKDF2_ITERATIONS = 100000
KEY_BYTES_LEN = 32
IV_BYTES_LEN = 12
TAG_BYTES_LEN = 16
CHUNK_SIZE = 1024 * 1024  # 1 MB streaming buffer


# ---------------------------------------------------------------------------
# Native OpenSSL Ctypes AES-256-GCM Engine with Node.js Fallback
# ---------------------------------------------------------------------------

_CRYPTO_LIB = None
_CRYPTO_INITIALIZED = False


def _get_crypto_lib():
    global _CRYPTO_LIB, _CRYPTO_INITIALIZED
    if _CRYPTO_INITIALIZED:
        return _CRYPTO_LIB

    _CRYPTO_INITIALIZED = True
    candidates = [
        "/opt/homebrew/lib/libcrypto.dylib",
        "/usr/local/lib/libcrypto.dylib",
        ctypes.util.find_library("crypto"),
    ]

    for path in candidates:
        if not path or not os.path.exists(path):
            continue
        try:
            lib = ctypes.CDLL(path)
            # Configure function prototypes
            lib.EVP_CIPHER_CTX_new.restype = ctypes.c_void_p
            lib.EVP_CIPHER_CTX_free.argtypes = [ctypes.c_void_p]
            lib.EVP_aes_256_gcm.restype = ctypes.c_void_p

            lib.EVP_EncryptInit_ex.argtypes = [
                ctypes.c_void_p,
                ctypes.c_void_p,
                ctypes.c_void_p,
                ctypes.c_char_p,
                ctypes.c_char_p,
            ]
            lib.EVP_EncryptInit_ex.restype = ctypes.c_int

            lib.EVP_CIPHER_CTX_ctrl.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_void_p]
            lib.EVP_CIPHER_CTX_ctrl.restype = ctypes.c_int

            lib.EVP_EncryptUpdate.argtypes = [
                ctypes.c_void_p,
                ctypes.c_void_p,
                ctypes.POINTER(ctypes.c_int),
                ctypes.c_char_p,
                ctypes.c_int,
            ]
            lib.EVP_EncryptUpdate.restype = ctypes.c_int

            lib.EVP_EncryptFinal_ex.argtypes = [
                ctypes.c_void_p,
                ctypes.c_void_p,
                ctypes.POINTER(ctypes.c_int),
            ]
            lib.EVP_EncryptFinal_ex.restype = ctypes.c_int

            lib.EVP_DecryptInit_ex.argtypes = [
                ctypes.c_void_p,
                ctypes.c_void_p,
                ctypes.c_void_p,
                ctypes.c_char_p,
                ctypes.c_char_p,
            ]
            lib.EVP_DecryptInit_ex.restype = ctypes.c_int

            lib.EVP_DecryptUpdate.argtypes = [
                ctypes.c_void_p,
                ctypes.c_void_p,
                ctypes.POINTER(ctypes.c_int),
                ctypes.c_char_p,
                ctypes.c_int,
            ]
            lib.EVP_DecryptUpdate.restype = ctypes.c_int

            lib.EVP_DecryptFinal_ex.argtypes = [
                ctypes.c_void_p,
                ctypes.c_void_p,
                ctypes.POINTER(ctypes.c_int),
            ]
            lib.EVP_DecryptFinal_ex.restype = ctypes.c_int

            _CRYPTO_LIB = lib
            break
        except Exception:
            continue

    return _CRYPTO_LIB


EVP_CTRL_GCM_SET_IVLEN = 0x9
EVP_CTRL_GCM_GET_TAG = 0x10
EVP_CTRL_GCM_SET_TAG = 0x11


def derive_aes_key(kdm_key: str, salt: bytes) -> bytes:
    """
    Derives a 256-bit AES key using PBKDF2-HMAC-SHA256 (100,000 iterations).
    Produces the exact same 32 bytes as Web Crypto's crypto.subtle.deriveKey.
    """
    norm_key = kdm_key.strip().upper()
    return hashlib.pbkdf2_hmac("sha256", norm_key.encode("utf-8"), salt, PBKDF2_ITERATIONS, KEY_BYTES_LEN)


def compute_file_sha256(path: str) -> str:
    """Computes the full SHA-256 hash of a file efficiently in 64 KB chunks."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def encrypt_file_gcm(key: bytes, iv: bytes, src_path: str, dst_path: str):
    """
    Full-file AES-256-GCM encryption with streaming buffer.
    Writes: [12-byte IV] + [AES-256-GCM ciphertext] + [16-byte auth tag].
    """
    lib = _get_crypto_lib()
    if lib:
        ctx = lib.EVP_CIPHER_CTX_new()
        try:
            lib.EVP_EncryptInit_ex(ctx, lib.EVP_aes_256_gcm(), None, None, None)
            lib.EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_GCM_SET_IVLEN, len(iv), None)
            lib.EVP_EncryptInit_ex(ctx, None, None, key, iv)

            out_buf = ctypes.create_string_buffer(CHUNK_SIZE + 16)
            out_len = ctypes.c_int(0)

            os.makedirs(os.path.dirname(dst_path), exist_ok=True)
            with open(src_path, "rb") as fin, open(dst_path, "wb") as fout:
                fout.write(iv)
                while True:
                    chunk = fin.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    lib.EVP_EncryptUpdate(ctx, ctypes.byref(out_buf), ctypes.byref(out_len), chunk, len(chunk))
                    if out_len.value > 0:
                        fout.write(out_buf.raw[: out_len.value])

                final_len = ctypes.c_int(0)
                dummy = ctypes.create_string_buffer(16)
                lib.EVP_EncryptFinal_ex(ctx, ctypes.byref(dummy), ctypes.byref(final_len))
                if final_len.value > 0:
                    fout.write(dummy.raw[: final_len.value])

                tag = ctypes.create_string_buffer(TAG_BYTES_LEN)
                lib.EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_GCM_GET_TAG, TAG_BYTES_LEN, tag)
                fout.write(tag.raw)
        finally:
            lib.EVP_CIPHER_CTX_free(ctx)
    else:
        # Node.js fallback
        node_script = """
        const fs = require('fs');
        const crypto = require('crypto');
        const [,, kHex, ivHex, sP, dP] = process.argv;
        const key = Buffer.from(kHex, 'hex');
        const iv = Buffer.from(ivHex, 'hex');
        const cipher = crypto.createCipheriv('aes-256-gcm', key, iv);
        const inStream = fs.createReadStream(sP);
        const outStream = fs.createWriteStream(dP);
        outStream.write(iv);
        inStream.pipe(cipher).pipe(outStream, { end: false });
        cipher.on('end', () => {
          outStream.write(cipher.getAuthTag());
          outStream.end();
        });
        """
        os.makedirs(os.path.dirname(dst_path), exist_ok=True)
        res = subprocess.run(
            ["node", "-e", node_script, key.hex(), iv.hex(), src_path, dst_path],
            capture_output=True,
            text=True,
        )
        if res.returncode != 0:
            raise RuntimeError(f"Encryption failed via Node fallback: {res.stderr}")


def decrypt_file_gcm(key: bytes, enc_path: str, dst_path: str, expected_iv: Optional[bytes] = None):
    """
    Decrypts an .evotrap package file and restores original bytes.
    Validates the 16-byte GCM authentication tag before completing.
    """
    file_size = os.path.getsize(enc_path)
    if file_size < (IV_BYTES_LEN + TAG_BYTES_LEN):
        raise ValueError(f"Corrupt or incomplete .evotrap file: '{enc_path}' ({file_size} bytes)")

    lib = _get_crypto_lib()
    if lib:
        dctx = lib.EVP_CIPHER_CTX_new()
        try:
            with open(enc_path, "rb") as fin:
                file_iv = fin.read(IV_BYTES_LEN)
                iv = expected_iv if expected_iv else file_iv

                lib.EVP_DecryptInit_ex(dctx, lib.EVP_aes_256_gcm(), None, None, None)
                lib.EVP_CIPHER_CTX_ctrl(dctx, EVP_CTRL_GCM_SET_IVLEN, len(iv), None)
                lib.EVP_DecryptInit_ex(dctx, None, None, key, iv)

                ciphertext_len = file_size - IV_BYTES_LEN - TAG_BYTES_LEN
                remaining = ciphertext_len

                os.makedirs(os.path.dirname(dst_path), exist_ok=True)
                with open(dst_path, "wb") as fout:
                    dout_buf = ctypes.create_string_buffer(CHUNK_SIZE + 16)
                    dout_len = ctypes.c_int(0)
                    while remaining > 0:
                        to_read = min(CHUNK_SIZE, remaining)
                        chunk = fin.read(to_read)
                        if not chunk:
                            break
                        remaining -= len(chunk)
                        lib.EVP_DecryptUpdate(dctx, ctypes.byref(dout_buf), ctypes.byref(dout_len), chunk, len(chunk))
                        if dout_len.value > 0:
                            fout.write(dout_buf.raw[: dout_len.value])

                    tag_read = fin.read(TAG_BYTES_LEN)
                    tag_buf = ctypes.create_string_buffer(tag_read)
                    lib.EVP_CIPHER_CTX_ctrl(dctx, EVP_CTRL_GCM_SET_TAG, TAG_BYTES_LEN, tag_buf)

                    dfinal_len = ctypes.c_int(0)
                    dummy = ctypes.create_string_buffer(16)
                    ret = lib.EVP_DecryptFinal_ex(dctx, ctypes.byref(dummy), ctypes.byref(dfinal_len))
                    if ret <= 0:
                        raise ValueError(f"Decryption authentication failed for '{enc_path}'. Invalid KDM key or corrupted file.")
                    if dfinal_len.value > 0:
                        fout.write(dummy.raw[: dfinal_len.value])
        finally:
            lib.EVP_CIPHER_CTX_free(dctx)
    else:
        # Node.js fallback
        node_script = """
        const fs = require('fs');
        const crypto = require('crypto');
        const [,, kHex, eP, dP] = process.argv;
        const key = Buffer.from(kHex, 'hex');
        const fileBytes = fs.readFileSync(eP);
        const iv = fileBytes.subarray(0, 12);
        const tag = fileBytes.subarray(fileBytes.length - 16);
        const ciphertext = fileBytes.subarray(12, fileBytes.length - 16);
        const decipher = crypto.createDecipheriv('aes-256-gcm', key, iv);
        decipher.setAuthTag(tag);
        const decrypted = Buffer.concat([decipher.update(ciphertext), decipher.final()]);
        fs.writeFileSync(dP, decrypted);
        """
        os.makedirs(os.path.dirname(dst_path), exist_ok=True)
        res = subprocess.run(
            ["node", "-e", node_script, key.hex(), enc_path, dst_path],
            capture_output=True,
            text=True,
        )
        if res.returncode != 0:
            raise ValueError(f"Decryption failed via Node fallback: {res.stderr}")


# ---------------------------------------------------------------------------
# Server Integration Helpers
# ---------------------------------------------------------------------------

def fetch_booking_info(server_url: str, booking_id: str, role: Optional[str] = None) -> Dict:
    """Queries EvoStudio server for booking metadata and KDM release key status."""
    url = f"{server_url.rstrip('/')}/api/evotrap/booking-info?booking_id={urllib.parse.quote(booking_id)}"
    if role:
        url += f"&role={urllib.parse.quote(role)}"
    req = urllib.request.Request(url, headers={"User-Agent": "EvoTrap/2.0"})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_msg = e.read().decode("utf-8", errors="ignore")
        try:
            err_json = json.loads(err_msg)
            raise RuntimeError(err_json.get("error", f"HTTP {e.code}"))
        except json.JSONDecodeError:
            raise RuntimeError(f"HTTP {e.code}: {e.reason}")
    except Exception as e:
        raise RuntimeError(f"Could not connect to EvoStudio server at {server_url}: {e}")


def register_lock_with_server(
    server_url: str,
    booking_id: str,
    file_count: int,
    manifest_backup: Optional[Dict] = None,
) -> bool:
    """Notifies EvoStudio server of locked deliverable package and stores manifest backup in vault."""
    url = f"{server_url.rstrip('/')}/api/evotrap/register-lock"
    payload_data = {"booking_id": booking_id, "file_count": file_count}
    if manifest_backup:
        payload_data["manifest_backup"] = manifest_backup
    payload = json.dumps(payload_data).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": "EvoTrap/2.0"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return bool(data.get("ok"))
    except Exception:
        return False


IGNORED_SYSTEM_NAMES = {
    "thumbs.db",
    "desktop.ini",
    "ehthumbs.db",
    "ehthumbs_vista.db",
}


def clean_locked_folder_name(name: str) -> str:
    """Strips trailing _evotrap / .evotrap suffixes from a locked folder name."""
    cleaned = (name or "").strip()
    while cleaned.lower().endswith("_evotrap") or cleaned.lower().endswith(".evotrap"):
        cleaned = cleaned[:-8]
    return cleaned or "Unlocked_Deliverables"


def is_lockable_file(filename: str) -> bool:
    """Checks if a file is an eligible deliverable rather than OS metadata."""
    if filename.startswith("."):
        return False
    fn_lower = filename.lower()
    if fn_lower == "open_to_unlock.html" or fn_lower == "readme_evotrap.txt" or fn_lower.startswith("evotrap"):
        return False
    if fn_lower in IGNORED_SYSTEM_NAMES:
        return False
    return True


def check_folder_permission(folder_path: str):
    """Verifies directory read access and raises clear error if blocked by macOS TCC."""
    try:
        with os.scandir(folder_path) as it:
            next(it, None)
    except (PermissionError, OSError) as e:
        is_perm = (
            isinstance(e, PermissionError)
            or getattr(e, "errno", None) in (1, 13)
            or "Operation not permitted" in str(e)
            or "Permission denied" in str(e)
        )
        if is_perm:
            raise PermissionError(
                f"macOS permission denied reading folder '{folder_path}'. "
                "Grant Terminal/Python access in System Settings → Privacy & Security, "
                "or move the test folder to ~/Desktop or /tmp."
            ) from e
        raise e


def collect_target_files(folder_path: str) -> List[str]:
    """Recursively walks folder_path and collects relative paths of ALL non-system deliverable files."""
    folder_path = os.path.abspath(folder_path)
    check_folder_permission(folder_path)

    def on_walk_error(err: OSError):
        is_perm = (
            isinstance(err, PermissionError)
            or getattr(err, "errno", None) in (1, 13)
            or "Operation not permitted" in str(err)
            or "Permission denied" in str(err)
        )
        if is_perm:
            raise PermissionError(
                f"macOS permission denied reading folder '{err.filename or folder_path}'."
            ) from err
        raise err

    targets = []
    for root, dirs, files in os.walk(folder_path, onerror=on_walk_error):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for file in sorted(files):
            if not is_lockable_file(file):
                continue
            full_path = os.path.join(root, file)
            if os.path.isfile(full_path):
                rel = os.path.relpath(full_path, folder_path)
                targets.append(rel)
    return targets


def inspect_folder(folder_path: str) -> Dict:
    """
    Inspects a target deliverable folder and returns its lock status.
    If .evotrap_manifest.json is present, returns status 'locked'.
    Otherwise returns status 'unlocked' with file count.
    """
    folder_path = os.path.abspath(folder_path)
    if not os.path.isdir(folder_path):
        raise ValueError(f"Folder '{folder_path}' does not exist or is not a directory.")

    check_folder_permission(folder_path)

    manifest_path = os.path.join(folder_path, MANIFEST_FILENAME)
    if os.path.exists(manifest_path):
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)
        return {
            "ok": True,
            "status": "locked",
            "folder_path": folder_path,
            "booking_id": manifest.get("booking_id"),
            "booking_code": manifest.get("booking_code"),
            "project_title": manifest.get("project_title"),
            "studio_name": manifest.get("studio_name"),
            "balance_due": manifest.get("balance_due", 0),
            "file_count": manifest.get("file_count") or len(manifest.get("files", [])),
            "locked_at": manifest.get("locked_at"),
            "preview_url": manifest.get("preview_url"),
        }
    else:
        files = collect_target_files(folder_path)
        return {
            "ok": True,
            "status": "unlocked",
            "folder_path": folder_path,
            "file_count": len(files),
            "files": files,
            "message": "Folder is not locked by EvoTrap",
        }


def generate_release_key() -> str:
    """Generates a 20-character KDM release key (EVO-XXXX-XXXX-XXXX-XXXX)."""
    chars = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
    seg = lambda n: "".join(secrets.choice(chars) for _ in range(n))
    return f"EVO-{seg(4)}-{seg(4)}-{seg(4)}-{seg(4)}"


# ---------------------------------------------------------------------------
# Copy-on-Export Non-Destructive Packaging (AES-256-GCM)
# ---------------------------------------------------------------------------

def export_package(
    source_dir: str,
    dest_dir: str,
    booking_id: str,
    key: Optional[str] = None,
    server_url: str = DEFAULT_SERVER,
    create_subfolder: bool = False,
) -> Dict:
    """
    Non-destructively exports the source master folder to dest_dir as full-file AES-256-GCM packages.
    1. NEVER writes to or modifies source_dir.
    2. Refuses if source_dir == dest_dir.
    3. When create_subfolder=True, writes into <dest_dir>/<source_name>_evotrap/.
    4. Writes <rel_path>.evotrap, .evotrap_manifest.json, and README_EVOTRAP.txt.
    """
    source_dir = os.path.abspath(source_dir)
    dest_dir = os.path.abspath(dest_dir)
    if create_subfolder:
        dest_dir = os.path.join(dest_dir, f"{os.path.basename(source_dir)}_evotrap")

    if source_dir == dest_dir:
        raise ValueError("Source master folder and destination folder cannot be the same. EvoTrap never modifies original master files.")

    if not os.path.isdir(source_dir):
        raise ValueError(f"Source folder '{source_dir}' does not exist or is not a directory.")

    check_folder_permission(source_dir)

    target_files = collect_target_files(source_dir)
    if not target_files:
        raise RuntimeError(f"No media/project files found to lock in '{source_dir}'.")

    # Double-lock prevention in destination
    manifest_path = os.path.join(dest_dir, MANIFEST_FILENAME)
    if os.path.exists(manifest_path):
        bk_code = "Unknown"
        try:
            with open(manifest_path, "r", encoding="utf-8") as f:
                existing_manifest = json.load(f)
                bk_code = existing_manifest.get("booking_code") or existing_manifest.get("booking_id") or "Unknown"
        except Exception:
            pass
        raise RuntimeError(f"Destination folder is already locked by EvoTrap (Booking #{bk_code}). Unlock it before locking again.")

    booking_info = None
    server_error = None
    try:
        booking_info = fetch_booking_info(server_url, booking_id, role="studio")
    except Exception as e:
        server_error = str(e)

    release_key = key
    if not release_key:
        if booking_info and booking_info.get("handoff_voucher"):
            release_key = booking_info["handoff_voucher"]
        else:
            release_key = generate_release_key()

    release_key = release_key.strip().upper()

    t0 = time.perf_counter()

    salt = secrets.token_bytes(16)
    salt_hex = salt.hex()
    aes_key = derive_aes_key(release_key, salt)

    os.makedirs(dest_dir, exist_ok=True)

    files_meta = []
    for rel_path in target_files:
        src_file = os.path.join(source_dir, rel_path)
        dst_enc_file = os.path.join(dest_dir, f"{rel_path}.evotrap")
        file_size = os.path.getsize(src_file)

        iv = secrets.token_bytes(IV_BYTES_LEN)
        encrypt_file_gcm(aes_key, iv, src_file, dst_enc_file)

        files_meta.append({
            "rel_path": rel_path,
            "evotrap_path": f"{rel_path}.evotrap",
            "size": file_size,
            "iv": iv.hex(),
        })

    booking_code = booking_info.get("booking_code") if booking_info else booking_id
    studio_name = booking_info.get("studio_name") if booking_info else "Partner Studio"
    project_title = booking_info.get("project_title") if booking_info else f"Studio Project ({booking_code})"
    balance_due = booking_info.get("balance_due") if booking_info else 0
    preview_url = booking_info.get("preview_url") if booking_info else "https://vimeo.com/showcase/atmos-reel"

    manifest_data = {
        "evotrap_version": 2,
        "algorithm": "AES-256-GCM",
        "kdf": "PBKDF2-HMAC-SHA256",
        "iterations": PBKDF2_ITERATIONS,
        "salt": salt_hex,
        "locked_at": datetime.now().isoformat(),
        "booking_id": booking_id,
        "booking_code": booking_code,
        "project_title": project_title,
        "studio_name": studio_name,
        "balance_due": balance_due,
        "preview_url": preview_url,
        "server_url": server_url,
        "file_count": len(target_files),
        "files": files_meta,
    }

    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, indent=2)

    readme_path = os.path.join(dest_dir, README_FILENAME)
    readme_lines = [
        "EvoTrap — Protected Studio Deliverables",
        "========================================",
        f"Project: {project_title}",
        f"Booking ID: {booking_id}",
        f"Booking Code: #{booking_code}",
        f"Studio: {studio_name}",
        "",
        "These files are encrypted with full-file AES-256-GCM.",
        "To unlock and restore the original master files:",
        f"1. Open: {EVOTRAP_PUBLIC_UNLOCK_URL}",
        '2. Switch to the "Unlock Deliverables" tab.',
        f"3. Select this folder ({os.path.basename(dest_dir)}) and pick a destination folder.",
        "4. Enter your 20-character KDM release key (or click Auto-Unlock after payment).",
        "",
    ]
    with open(readme_path, "w", encoding="utf-8") as f:
        f.write("\n".join(readme_lines))

    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    registered = register_lock_with_server(
        server_url, booking_id, len(target_files), manifest_backup=manifest_data
    )

    return {
        "ok": True,
        "source_folder": source_dir,
        "dest_folder": dest_dir,
        "booking_id": booking_id,
        "booking_code": booking_code,
        "file_count": len(target_files),
        "locked_files": len(target_files),
        "elapsed_ms": elapsed_ms,
        "server_registered": registered,
        "release_key": release_key,
        "manifest_path": manifest_path,
    }


def lock(source_folder: str, dest_folder: Optional[str] = None, *args, **kwargs) -> Dict:
    """Alias for export_package to maintain backwards compatibility while enforcing non-destructive export."""
    if not dest_folder:
        raise ValueError("EvoTrap v2 requires TWO folders: source master folder (read-only) and destination SSD folder. "
                         "Usage: evotrap.export_package(source_folder, dest_folder, booking_id=...)")
    return export_package(source_folder, dest_folder, *args, **kwargs)


# ---------------------------------------------------------------------------
# Decrypt / Unlock Functionality
# ---------------------------------------------------------------------------

def unlock(
    folder_path: str,
    key: Optional[str] = None,
    server_url: Optional[str] = None,
    dest_path: Optional[str] = None,
    create_subfolder: bool = False,
) -> Dict:
    """
    Decrypts all .evotrap packages in folder_path back to original cinema master files.
    Validates GCM authentication tag for 100% byte-for-byte integrity.
    Removes .evotrap files and manifest upon successful restoration.
    """
    folder_path = os.path.abspath(folder_path)
    manifest_path = os.path.join(folder_path, MANIFEST_FILENAME)
    if not os.path.exists(manifest_path):
        raise RuntimeError(f"No {MANIFEST_FILENAME} found in '{folder_path}'. Folder is not an EvoTrap package.")

    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    srv = server_url or manifest.get("server_url") or DEFAULT_SERVER

    release_key = key
    if not release_key:
        info = fetch_booking_info(srv, manifest["booking_id"])
        if info.get("handoff_voucher"):
            release_key = info["handoff_voucher"]
        else:
            bal = info.get("balance_due", manifest.get("balance_due", 0))
            code = info.get("booking_code", manifest.get("booking_code"))
            raise RuntimeError(
                f"Booking #{code} is pending balance payment (₹{bal:,} due). "
                "Settle payment on EvoStudio or pass --key EVO-XXXX-XXXX-XXXX-XXXX."
            )

    release_key = release_key.strip().upper()

    salt_hex = manifest.get("salt") or manifest.get("key_salt")
    if not salt_hex:
        raise ValueError("Corrupt manifest: missing salt")

    salt = bytes.fromhex(salt_hex)
    aes_key = derive_aes_key(release_key, salt)

    t0 = time.perf_counter()
    files_meta = manifest.get("files", [])
    if dest_path:
        out_dir = os.path.abspath(dest_path)
        if create_subfolder:
            out_dir = os.path.join(out_dir, clean_locked_folder_name(os.path.basename(folder_path)))
    else:
        out_dir = folder_path

    # Support list or dict of files
    if isinstance(files_meta, dict):
        file_list = [{"rel_path": k, "evotrap_path": f"{k}.evotrap", "iv": v.get("iv")} for k, v in files_meta.items()]
    else:
        file_list = files_meta

    restored_count = 0
    for meta in file_list:
        rel_path = meta.get("rel_path")
        evotrap_rel = meta.get("evotrap_path") or f"{rel_path}.evotrap"
        enc_full = os.path.join(folder_path, evotrap_rel)

        if not os.path.exists(enc_full):
            # Check if without .evotrap
            plain_test = os.path.join(folder_path, rel_path)
            if os.path.exists(plain_test) and plain_test.endswith(".evotrap"):
                enc_full = plain_test
            else:
                continue

        dst_full = os.path.join(out_dir, rel_path)
        iv_bytes = bytes.fromhex(meta["iv"]) if meta.get("iv") else None

        decrypt_file_gcm(aes_key, enc_full, dst_full, expected_iv=iv_bytes)
        restored_count += 1

        # Delete encrypted .evotrap file if decrypting in-place
        if out_dir == folder_path and os.path.exists(enc_full) and enc_full != dst_full:
            os.remove(enc_full)

    # Clean up manifest and README on successful in-place unlock
    if out_dir == folder_path:
        if os.path.exists(manifest_path):
            os.remove(manifest_path)
        readme_path = os.path.join(folder_path, README_FILENAME)
        if os.path.exists(readme_path):
            os.remove(readme_path)

    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    return {
        "ok": True,
        "folder_path": folder_path,
        "file_count": restored_count,
        "restored_count": restored_count,
        "elapsed_ms": elapsed_ms,
    }


# ---------------------------------------------------------------------------
# CLI Command Interface
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        prog="evotrap",
        description="EvoTrap — Non-Destructive Copy-on-Export AES-256-GCM Locker for Cinema Deliverables",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # export / lock command
    export_parser = subparsers.add_parser(
        "export",
        help="Export master deliverables to destination drive as encrypted .evotrap files (Source remains untouched)",
    )
    export_parser.add_argument("source", help="Source master folder path (Read-Only)")
    export_parser.add_argument("dest", help="Destination client SSD folder path")
    export_parser.add_argument("--booking", required=True, help="Associated Evostudio Booking ID or code")
    export_parser.add_argument("--key", help="Offline 20-character KDM key (EVO-XXXX-XXXX-XXXX-XXXX)")
    export_parser.add_argument("--server", default=DEFAULT_SERVER, help="Evostudio server URL")
    export_parser.add_argument("--subfolder", action="store_true", help="Create <source>_evotrap subfolder inside dest")

    # lock alias
    lock_parser = subparsers.add_parser("lock", help="Alias for export")
    lock_parser.add_argument("source", help="Source master folder path (Read-Only)")
    lock_parser.add_argument("dest", help="Destination client SSD folder path")
    lock_parser.add_argument("--booking", required=True, help="Associated Evostudio Booking ID or code")
    lock_parser.add_argument("--key", help="Offline 20-character KDM key (EVO-XXXX-XXXX-XXXX-XXXX)")
    lock_parser.add_argument("--server", default=DEFAULT_SERVER, help="Evostudio server URL")
    lock_parser.add_argument("--subfolder", action="store_true", help="Create <source>_evotrap subfolder inside dest")

    # unlock command
    unlock_parser = subparsers.add_parser("unlock", help="Decrypt .evotrap package on client drive")
    unlock_parser.add_argument("folder", help="Client folder containing .evotrap files")
    unlock_parser.add_argument("--key", help="20-character KDM key (EVO-XXXX-XXXX-XXXX-XXXX)")
    unlock_parser.add_argument("--server", default=DEFAULT_SERVER, help="Evostudio server URL")
    unlock_parser.add_argument("--dest", help="Optional output folder (defaults to in-place restoration)")
    unlock_parser.add_argument("--subfolder", action="store_true", help="Create <cleanedFolderName> inside --dest")

    # inspect command
    inspect_parser = subparsers.add_parser("inspect", help="Inspect deliverable or locked package folder")
    inspect_parser.add_argument("folder", help="Target folder path")

    args = parser.parse_args()

    if args.command in ("export", "lock"):
        try:
            res = export_package(
                source_dir=args.source,
                dest_dir=args.dest,
                booking_id=args.booking,
                key=args.key,
                server_url=args.server,
                create_subfolder=args.subfolder,
            )
            print(f"🔒 EvoTrap: Exported {res['file_count']} files to AES-256-GCM package in {res['elapsed_ms']:.1f} ms")
            print(f"   Source Master: {res['source_folder']} (100% UNTOUCHED)")
            print(f"   Target Package: {res['dest_folder']}")
            print(f"   KDM Release Key: {res['release_key']}")
        except Exception as e:
            print(f"❌ Error exporting package: {e}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "unlock":
        try:
            res = unlock(
                folder_path=args.folder,
                key=args.key,
                server_url=args.server,
                dest_path=args.dest,
                create_subfolder=args.subfolder,
            )
            print(f"🔓 EvoTrap: Restored {res['file_count']} files byte-for-byte in {res['elapsed_ms']:.1f} ms!")
        except Exception as e:
            print(f"❌ Error unlocking package: {e}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "inspect":
        try:
            res = inspect_folder(args.folder)
            print(json.dumps(res, indent=2))
        except Exception as e:
            print(f"❌ Error inspecting folder: {e}", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
