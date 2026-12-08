#!/usr/bin/env python3
"""
Automated Verification Suite for EvoTrap v2: Copy-on-Export AES-256-GCM (DCP + KDM)
Tests:
1. Non-destructive copy-on-export: Studio Source Master files remain 100% untouched.
2. Refusal if Source Master Folder == Destination SSD Folder.
3. Full-file AES-256-GCM encryption with 20-char KDM key (EVO-XXXX-XXXX-XXXX-XXXX) & PBKDF2 (100k iters).
4. No OPEN_TO_UNLOCK.html written anywhere.
5. Rejection of incorrect release keys via GCM auth tag verification.
6. Byte-for-byte restoration of multi-megabyte media and diverse cinema extensions (.mov, .wav, .xml, .srt, .ptx, .adm, .mxf, .mp4).
7. System metadata files (.DS_Store, Thumbs.db, etc.) strictly excluded.
8. Double-lock prevention in destination directory.
9. 2-way cross-compatibility with Node.js crypto.subtle (Python -> Web Crypto & Web Crypto -> Python).
10. CLI commands (evotrap.py export & evotrap.py unlock).
11. Server integration (/api/evotrap/booking-info, lock-folder, unlock-folder, inspect-folder).
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import evotrap
import server


def create_dummy_master_files(target_dir: str):
    """
    Creates realistic mock cinema audio/video deliverable files including
    industry-standard and non-standard extensions (.mov, .wav, .xml, .srt, .ptx, .adm, .mxf, .mp4).
    Also writes system metadata files (.DS_Store, ._*, Thumbs.db, desktop.ini)
    to verify they are strictly excluded.
    """
    files = {}

    # 1. 4 MB mock ProRes/QuickTime master (.mov)
    mov_path = os.path.join(target_dir, "Kadaloram_Trailer_Atmos_Master.mov")
    mov_header = b"\x00\x00\x00\x14ftypqt  \x00\x00\x00\x00qt  " + os.urandom(65536 - 20)
    mov_body = os.urandom(4 * 1024 * 1024 - 65536)
    with open(mov_path, "wb") as f:
        f.write(mov_header + mov_body)
    files["Kadaloram_Trailer_Atmos_Master.mov"] = evotrap.compute_file_sha256(mov_path)

    # 2. 1.5 MB mock 24-bit 48kHz WAV stem (.wav)
    wav_path = os.path.join(target_dir, "MadrasNights_Ep3_Dialog_Stems.wav")
    wav_header = b"RIFF\x00\x00\x00\x00WAVEfmt \x10\x00\x00\x00\x01\x00\x02\x00\x80>\x00\x00" + os.urandom(65536 - 24)
    wav_body = os.urandom(1500000 - 65536)
    with open(wav_path, "wb") as f:
        f.write(wav_header + wav_body)
    files["MadrasNights_Ep3_Dialog_Stems.wav"] = evotrap.compute_file_sha256(wav_path)

    # 3. Small XML file (< 64 KB, 2.5 KB) (.xml)
    xml_path = os.path.join(target_dir, "DCP_Manifest_Vol1.xml")
    xml_content = (
        '<?xml version="1.0" encoding="UTF-8"?>\n<VolumeIndex><AssetList>'
        + ("<Asset><Id>urn:uuid:8821</Id><ChunkList/></Asset>" * 50)
        + "</AssetList></VolumeIndex>"
    ).encode("utf-8")
    with open(xml_path, "wb") as f:
        f.write(xml_content)
    files["DCP_Manifest_Vol1.xml"] = evotrap.compute_file_sha256(xml_path)

    # 4. Nested subfolder subtitle file (.srt)
    sub_dir = os.path.join(target_dir, "Subtitles")
    os.makedirs(sub_dir, exist_ok=True)
    srt_path = os.path.join(sub_dir, "tamil_dialogue_clean.srt")
    srt_content = ("1\n00:00:01,000 --> 00:00:04,000\n[Atmospheric Background Score]\n\n" * 20).encode("utf-8")
    with open(srt_path, "wb") as f:
        f.write(srt_content)
    files[os.path.join("Subtitles", "tamil_dialogue_clean.srt")] = evotrap.compute_file_sha256(srt_path)

    # 5. Non-standard DAW extension: ProTools Session (.ptx) (128 KB)
    ptx_path = os.path.join(target_dir, "Feature_Final_Mix.ptx")
    ptx_content = b"PTX\x00" + os.urandom(128 * 1024 - 4)
    with open(ptx_path, "wb") as f:
        f.write(ptx_content)
    files["Feature_Final_Mix.ptx"] = evotrap.compute_file_sha256(ptx_path)

    # 6. Non-standard cinema extension: Dolby Atmos ADM BWF (.adm) (256 KB)
    adm_path = os.path.join(target_dir, "Dolby_Atmos_Reel1_Bed_Objects.adm")
    adm_content = b"RIFF\x00\x00\x00\x00WAVEchna" + os.urandom(256 * 1024 - 12)
    with open(adm_path, "wb") as f:
        f.write(adm_content)
    files["Dolby_Atmos_Reel1_Bed_Objects.adm"] = evotrap.compute_file_sha256(adm_path)

    # 7. Non-standard cinema extension: Material Exchange Format (.mxf) (512 KB)
    mxf_path = os.path.join(target_dir, "Feature_Grade_Reel1.mxf")
    mxf_content = b"\x06\x0e+4\x02\x05\x01\x01" + os.urandom(512 * 1024 - 8)
    with open(mxf_path, "wb") as f:
        f.write(mxf_content)
    files["Feature_Grade_Reel1.mxf"] = evotrap.compute_file_sha256(mxf_path)

    # 8. Non-standard proxy extension: Production Proxy MP4 (.mp4) (200 KB)
    mp4_path = os.path.join(target_dir, "Director_Review_Proxy.mp4")
    mp4_content = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + os.urandom(200 * 1024 - 24)
    with open(mp4_path, "wb") as f:
        f.write(mp4_content)
    files["Director_Review_Proxy.mp4"] = evotrap.compute_file_sha256(mp4_path)

    # --- System / Metadata files (Must be ignored by EvoTrap) ---
    ds_path = os.path.join(target_dir, ".DS_Store")
    with open(ds_path, "wb") as f:
        f.write(b"\x00\x00\x00\x01Bud1" + b"\x00" * 128)

    appledouble_path = os.path.join(target_dir, "._Feature_Grade_Reel1.mxf")
    with open(appledouble_path, "wb") as f:
        f.write(b"\x00\x05\x16\x07AppleDouble" + b"\x00" * 64)

    thumbs_path = os.path.join(target_dir, "Thumbs.db")
    with open(thumbs_path, "wb") as f:
        f.write(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 256)

    ini_path = os.path.join(target_dir, "desktop.ini")
    with open(ini_path, "wb") as f:
        f.write(b"[.ShellClassInfo]\nIconFile=folder.ico\nIconIndex=0\n")

    return files


def run_tests():
    print("=" * 70)
    print("RUNNING EVOTRAP V2 (COPY-ON-EXPORT AES-256-GCM) VERIFICATION SUITE")
    print("=" * 70)

    # Setup database
    if os.path.exists(server.DB_PATH):
        os.remove(server.DB_PATH)
    server.init_db()

    temp_root = tempfile.mkdtemp(prefix="evotrap_v2_test_")
    try:
        source_dir = os.path.join(temp_root, "Studio_Master_Storage")
        dest_dir = os.path.join(temp_root, "Client_Samsung_T7_SSD")
        os.makedirs(source_dir, exist_ok=True)
        os.makedirs(dest_dir, exist_ok=True)

        # Step 1: Create dummy master deliverables in source_dir
        print("\n[Step 1] Creating mock cinema deliverables in studio master storage...")
        orig_checksums = create_dummy_master_files(source_dir)
        source_stat_before = {}
        for rel_p, csum in orig_checksums.items():
            full_p = os.path.join(source_dir, rel_p)
            st = os.stat(full_p)
            source_stat_before[rel_p] = (st.st_size, st.st_mtime, csum)
            print(f"  ✓ {rel_p} ({st.st_size:,} bytes) SHA-256: {csum[:16]}...")

        # Step 2: Refuse if Source == Destination
        print("\n[Step 2] Testing safety guard: Refuse if Source == Destination...")
        try:
            evotrap.export_package(source_dir, source_dir, booking_id="bk-101", key="EVO-8810-9K4M-7X2W-5B3Q")
            assert False, "Should raise ValueError when source_dir == dest_dir"
        except ValueError as ve:
            assert "cannot be the same" in str(ve)
            print(f"  ✓ Correctly refused identical source and dest folders: {ve}")

        # Step 3: Non-destructive Copy-on-Export to Destination SSD
        print("\n[Step 3] Exporting deliverables to Client SSD via AES-256-GCM...")
        kdm_key = "EVO-8810-9K4M-7X2W-5B3Q"
        export_res = evotrap.export_package(
            source_dir=source_dir,
            dest_dir=dest_dir,
            booking_id="bk-101",
            key=kdm_key,
        )
        print(f"  ✓ Exported & encrypted {export_res['file_count']} files in {export_res['elapsed_ms']:.2f} ms")
        assert export_res["file_count"] == len(orig_checksums)
        assert export_res["release_key"] == kdm_key

        # Step 4: Verify 100% of files in Source Master Folder remain completely untouched
        print("\n[Step 4] Verifying Source Master Folder files remain 100% untouched...")
        for rel_p, (sz_b, mtime_b, csum_b) in source_stat_before.items():
            full_p = os.path.join(source_dir, rel_p)
            st_now = os.stat(full_p)
            assert st_now.st_size == sz_b, f"Source file {rel_p} size changed!"
            assert st_now.st_mtime == mtime_b, f"Source file {rel_p} modification time changed!"
            csum_now = evotrap.compute_file_sha256(full_p)
            assert csum_now == csum_b, f"Source file {rel_p} checksum changed! Original was modified!"
        print("  ✓ 100% of source master files are completely untouched and unmodified!")

        # Step 5: Verify Destination SSD artifacts (.evotrap, manifest, no OPEN_TO_UNLOCK.html)
        print("\n[Step 5] Auditing Destination SSD package (.evotrap files & manifest)...")
        manifest_p = os.path.join(dest_dir, evotrap.MANIFEST_FILENAME)
        assert os.path.exists(manifest_p), f"Manifest {manifest_p} must exist in destination"
        assert not os.path.exists(os.path.join(dest_dir, "OPEN_TO_UNLOCK.html")), "OPEN_TO_UNLOCK.html must NOT exist"
        assert not os.path.exists(os.path.join(source_dir, "OPEN_TO_UNLOCK.html")), "OPEN_TO_UNLOCK.html must NOT exist in source"

        with open(manifest_p, "r", encoding="utf-8") as f:
            manifest_data = json.load(f)
        assert manifest_data["evotrap_version"] == 2
        assert manifest_data["algorithm"] == "AES-256-GCM"
        assert manifest_data["iterations"] == 100000
        assert "salt" in manifest_data

        # Manifest hardening: plaintext key and raw headers must not be in manifest
        manifest_raw = json.dumps(manifest_data)
        assert kdm_key not in manifest_raw, "Plaintext KDM key leaked in manifest!"
        assert "ftypqt" not in manifest_raw, "Plaintext magic bytes leaked in manifest!"
        print("  ✓ Manifest hardening verified: zero plaintext keys, zero raw headers, no HTML files")

        for rel_p, orig_csum in orig_checksums.items():
            enc_file = os.path.join(dest_dir, f"{rel_p}.evotrap")
            assert os.path.exists(enc_file), f"Encrypted package {enc_file} missing!"
            enc_csum = evotrap.compute_file_sha256(enc_file)
            assert enc_csum != orig_csum, f"File {rel_p} was not encrypted!"

            # Check format: [12-byte IV] + [ciphertext] + [16-byte tag]
            enc_sz = os.path.getsize(enc_file)
            orig_sz = os.path.getsize(os.path.join(source_dir, rel_p))
            assert enc_sz == orig_sz + 12 + 16, f"Encrypted size mismatch: {enc_sz} != {orig_sz + 28}"

            # Check that raw file header does not appear in ciphertext
            with open(enc_file, "rb") as ef:
                enc_bytes = ef.read(64)
                assert b"ftypqt" not in enc_bytes and b"RIFF" not in enc_bytes
            print(f"  ✓ {rel_p}.evotrap: Full-file AES-256-GCM verified ({enc_sz:,} bytes)")

        # Step 6: Verify Double-Lock Prevention in destination
        print("\n[Step 6] Testing Double-Lock Prevention on Destination SSD...")
        try:
            evotrap.export_package(source_dir, dest_dir, booking_id="bk-101", key=kdm_key)
            assert False, "Should raise RuntimeError on already locked destination"
        except RuntimeError as re:
            assert "already locked by EvoTrap" in str(re)
            print(f"  ✓ Double-lock guard correctly aborted: {re}")

        # Step 7: Verify rejection of invalid 20-char key
        print("\n[Step 7] Testing security against wrong 20-char key...")
        wrong_key = "EVO-0000-0000-0000-0000"
        try:
            evotrap.unlock(folder_path=dest_dir, key=wrong_key)
            assert False, "Should raise RuntimeError/ValueError on wrong key"
        except (RuntimeError, ValueError) as e:
            assert "tag" in str(e).lower() or "decryption failed" in str(e).lower() or "invalid" in str(e).lower()
            print(f"  ✓ Correctly rejected wrong key '{wrong_key}': {e}")

        # Step 8: Decrypt and restore destination files using valid 20-char key
        print("\n[Step 8] Decrypting Destination SSD with valid 20-char KDM key...")
        unlock_res = evotrap.unlock(folder_path=dest_dir, key=kdm_key)
        print(f"  ✓ Decrypted {unlock_res['file_count']} files in {unlock_res['elapsed_ms']:.2f} ms")
        assert unlock_res["file_count"] == len(orig_checksums)
        assert not os.path.exists(manifest_p), "Manifest must be removed after successful unlock"

        # Assert 100% byte-for-byte match with original source master files
        print("\n[Step 9] Asserting 100% byte-for-byte SHA-256 match with original master files...")
        for rel_p, orig_csum in orig_checksums.items():
            restored_p = os.path.join(dest_dir, rel_p)
            assert os.path.exists(restored_p), f"Restored file {restored_p} does not exist!"
            restored_csum = evotrap.compute_file_sha256(restored_p)
            assert restored_csum == orig_csum, f"Integrity failure for {rel_p}: {restored_csum} != {orig_csum}"
            print(f"  ✓ {rel_p}: 100% byte-for-byte SHA-256 match ({restored_csum[:16]}...)")

        # Step 10: 2-Way Cross-Compatibility with Node.js crypto.subtle (Web Crypto)
        print("\n[Step 10] Testing 2-Way cross-compatibility with Node.js crypto.subtle (Web Crypto)...")
        node_check = subprocess.run(["node", "-v"], capture_output=True, text=True)
        if node_check.returncode == 0:
            print(f"  ✓ Detected Node.js ({node_check.stdout.strip()})")

            # 10a: Python exports -> Node.js decrypts with Web Crypto
            node_dest_dir = os.path.join(temp_root, "Node_WebCrypto_Dest")
            os.makedirs(node_dest_dir, exist_ok=True)
            cross_key = "EVO-9944-7722-1133-5588"
            evotrap.export_package(source_dir, node_dest_dir, booking_id="bk-101", key=cross_key)

            node_decrypt_script = """
            const fs = require('fs');
            const path = require('path');
            const crypto = require('crypto').webcrypto;

            async function deriveKey(keyStr, saltHex) {
              const enc = new TextEncoder();
              const keyMaterial = await crypto.subtle.importKey(
                'raw', enc.encode(keyStr.trim().toUpperCase()), { name: 'PBKDF2' }, false, ['deriveKey']
              );
              return await crypto.subtle.deriveKey(
                { name: 'PBKDF2', salt: Buffer.from(saltHex, 'hex'), iterations: 100000, hash: 'SHA-256' },
                keyMaterial, { name: 'AES-GCM', length: 256 }, false, ['decrypt']
              );
            }

            async function run(folder, key) {
              const mPath = path.join(folder, '.evotrap_manifest.json');
              const manifest = JSON.parse(fs.readFileSync(mPath, 'utf8'));
              const aesKey = await deriveKey(key, manifest.salt);

              for (const item of manifest.files) {
                const encP = path.join(folder, item.evotrap_path);
                const buf = fs.readFileSync(encP);
                const iv = buf.subarray(0, 12);
                const cipherAndTag = buf.subarray(12);
                const dec = await crypto.subtle.decrypt({ name: 'AES-GCM', iv }, aesKey, cipherAndTag);
                const outP = path.join(folder, item.rel_path);
                fs.writeFileSync(outP, Buffer.from(dec));
                fs.unlinkSync(encP);
              }
              fs.unlinkSync(mPath);
              console.log('SUCCESS_NODE_DECRYPT');
            }
            run(process.argv[1], process.argv[2]);
            """
            p_node = subprocess.run(["node", "-e", node_decrypt_script, node_dest_dir, cross_key], capture_output=True, text=True)
            assert "SUCCESS_NODE_DECRYPT" in p_node.stdout, f"Node Web Crypto decrypt failed: {p_node.stderr}"

            # Verify files decrypted by Node.js match original source files
            for rel_p, orig_csum in orig_checksums.items():
                p = os.path.join(node_dest_dir, rel_p)
                assert evotrap.compute_file_sha256(p) == orig_csum, f"Mismatch in Node decrypted file {rel_p}"
            print("  ✓ Flow A verified: Python evotrap.export_package -> Node.js crypto.subtle (100% SHA-256 match)")

            # 10b: Node.js Web Crypto exports -> Python decrypts
            node_src_dir = os.path.join(temp_root, "Node_Export_Dir")
            os.makedirs(node_src_dir, exist_ok=True)
            node_export_script = """
            const fs = require('fs');
            const path = require('path');
            const crypto = require('crypto').webcrypto;

            async function deriveKey(keyStr, saltBytes) {
              const enc = new TextEncoder();
              const keyMaterial = await crypto.subtle.importKey(
                'raw', enc.encode(keyStr.trim().toUpperCase()), { name: 'PBKDF2' }, false, ['deriveKey']
              );
              return await crypto.subtle.deriveKey(
                { name: 'PBKDF2', salt: saltBytes, iterations: 100000, hash: 'SHA-256' },
                keyMaterial, { name: 'AES-GCM', length: 256 }, false, ['encrypt']
              );
            }

            async function run(sourceDir, destDir, key) {
              const enc = new TextEncoder();
              const saltBytes = new Uint8Array(16);
              require('crypto').randomFillSync(saltBytes);
              const saltHex = Buffer.from(saltBytes).toString('hex');

              const aesKey = await deriveKey(key, saltBytes);
              const relPath = 'Cinema_Master_Stem.wav';
              const fileData = Buffer.from('RIFF_MOCK_DOLBY_ATMOS_CINEMA_24BIT_STEM_DATA_2026');

              const iv = new Uint8Array(12);
              require('crypto').randomFillSync(iv);

              const cipherAndTag = await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, aesKey, fileData);
              const combined = Buffer.concat([Buffer.from(iv), Buffer.from(cipherAndTag)]);

              const encFilePath = path.join(destDir, relPath + '.evotrap');
              fs.writeFileSync(encFilePath, combined);

              const manifest = {
                evotrap_version: 2,
                algorithm: 'AES-256-GCM',
                kdf: 'PBKDF2-HMAC-SHA256',
                iterations: 100000,
                salt: saltHex,
                booking_id: 'bk-101',
                booking_code: 'EVO-2026-801',
                file_count: 1,
                files: [{ rel_path: relPath, evotrap_path: relPath + '.evotrap', size: fileData.length, iv: Buffer.from(iv).toString('hex') }]
              };
              fs.writeFileSync(path.join(destDir, '.evotrap_manifest.json'), JSON.stringify(manifest, null, 2));
              console.log('SUCCESS_NODE_EXPORT');
            }
            run(process.argv[1], process.argv[2], process.argv[3]);
            """
            cross_key_b = "EVO-2233-4455-6677-8899"
            p_node_exp = subprocess.run(["node", "-e", node_export_script, source_dir, node_src_dir, cross_key_b], capture_output=True, text=True)
            assert "SUCCESS_NODE_EXPORT" in p_node_exp.stdout, f"Node export failed: {p_node_exp.stderr}"

            # Decrypt with Python evotrap.unlock
            evotrap.unlock(node_src_dir, key=cross_key_b)
            restored_stem = os.path.join(node_src_dir, "Cinema_Master_Stem.wav")
            assert os.path.exists(restored_stem)
            with open(restored_stem, "rb") as rf:
                assert rf.read() == b"RIFF_MOCK_DOLBY_ATMOS_CINEMA_24BIT_STEM_DATA_2026"
            print("  ✓ Flow B verified: Node.js crypto.subtle export -> Python evotrap.unlock (100% SHA-256 match)")
        else:
            print("  ⚠️ Node.js not detected; skipped Web Crypto integration test")

        # Step 11: Test CLI invocation (evotrap.py export & evotrap.py unlock)
        print("\n[Step 11] Testing CLI commands (evotrap.py export & evotrap.py unlock)...")
        cli_dest_dir = os.path.join(temp_root, "CLI_Dest_SSD")
        os.makedirs(cli_dest_dir, exist_ok=True)
        cli_key = "EVO-4920-3P8Q-5M7K-2N9X"

        cli_exp_cmd = [
            sys.executable,
            "evotrap.py",
            "export",
            source_dir,
            cli_dest_dir,
            "--booking",
            "bk-102",
            "--key",
            cli_key,
        ]
        p_exp = subprocess.run(cli_exp_cmd, capture_output=True, text=True)
        assert p_exp.returncode == 0, f"CLI export failed: {p_exp.stderr}"
        assert f"Exported {len(orig_checksums)} files" in p_exp.stdout
        print(f"  ✓ CLI export output: {p_exp.stdout.strip().splitlines()[0]}")

        cli_unl_cmd = [
            sys.executable,
            "evotrap.py",
            "unlock",
            cli_dest_dir,
            "--key",
            cli_key,
        ]
        p_unl = subprocess.run(cli_unl_cmd, capture_output=True, text=True)
        assert p_unl.returncode == 0, f"CLI unlock failed: {p_unl.stderr}"
        assert f"Restored {len(orig_checksums)} files byte-for-byte" in p_unl.stdout
        print(f"  ✓ CLI unlock output: {p_unl.stdout.strip().splitlines()[0]}")

        for rel_p, orig_csum in orig_checksums.items():
            assert evotrap.compute_file_sha256(os.path.join(cli_dest_dir, rel_p)) == orig_csum
        print("  ✓ All files verified byte-for-byte after CLI roundtrip!")

        # Step 12: Test Server Endpoints
        print("\n[Step 12] Testing server.py endpoints with 20-char KDM keys...")
        import urllib.parse

        class MockHandler(server.EvostudioHandler):
            def __init__(self, headers=None):
                self.status = 200
                self.data = None
                self.headers = headers or {}

            def _send_json(self, d, s=200, headers=None):
                self.status = s
                self.data = d

        # 12a: Creator query hides voucher
        h = MockHandler()
        h.handle_evotrap_booking_info(urllib.parse.urlparse("/api/evotrap/booking-info?booking_id=bk-101"))
        assert h.data["handoff_voucher"] is None, "Creator query must not reveal unreleased voucher"
        assert h.data["balance_due"] == 7290

        # 12b: Authenticated studio query returns 20-char voucher
        stu1_token = server.create_session_token("usr-studio-1-owner", "studio", studio_id="stu-1", staff_role="owner")
        h_studio = MockHandler(headers={"Authorization": f"Bearer {stu1_token}"})
        h_studio.handle_evotrap_booking_info(urllib.parse.urlparse("/api/evotrap/booking-info?booking_id=bk-101"))
        assert h_studio.data["handoff_voucher"] == "EVO-8810-9K4M-7X2W-5B3Q"
        assert len(h_studio.data["handoff_voucher"]) == 23  # EVO-XXXX-XXXX-XXXX-XXXX
        print(f"  ✓ Server returns 20-char KDM key ({h_studio.data['handoff_voucher']}) to authenticated studio")

        # 12c: /api/evotrap/lock-folder with source_folder & dest_folder
        server_dest_dir = os.path.join(temp_root, "Server_Lock_Dest")
        os.makedirs(server_dest_dir, exist_ok=True)
        h_lock_srv = MockHandler(headers={"Authorization": f"Bearer {stu1_token}"})
        h_lock_srv.handle_evotrap_lock_folder({
            "source_folder": source_dir,
            "dest_folder": server_dest_dir,
            "booking_id": "bk-101"
        })
        assert h_lock_srv.status == 200, f"Expected 200 OK, got {h_lock_srv.status}: {h_lock_srv.data}"
        assert h_lock_srv.data["ok"] is True
        assert h_lock_srv.data["locked_files"] == len(orig_checksums)
        assert os.path.exists(os.path.join(server_dest_dir, evotrap.MANIFEST_FILENAME))
        print("  ✓ /api/evotrap/lock-folder completed non-destructive copy-on-export via server")

        # 12d: Attempt auto-unlock on unpaid booking -> 402
        h_unl_unpaid = MockHandler()
        h_unl_unpaid.handle_evotrap_unlock_folder({"folder_path": server_dest_dir})
        assert h_unl_unpaid.status == 402
        assert "Payment Pending" in h_unl_unpaid.data["error"]
        print("  ✓ /api/evotrap/unlock-folder safely rejected auto-unlock on unpaid booking (HTTP 402)")

        # 12e: Settle booking and auto-unlock
        conn = server.get_db()
        conn.execute("UPDATE bookings SET status = 'completed' WHERE id = 'bk-101'")
        conn.commit()
        conn.close()

        h_unl_paid = MockHandler()
        h_unl_paid.handle_evotrap_unlock_folder({"folder_path": server_dest_dir})
        assert h_unl_paid.status == 200
        assert h_unl_paid.data["ok"] is True
        for rel_p, orig_c in orig_checksums.items():
            assert evotrap.compute_file_sha256(os.path.join(server_dest_dir, rel_p)) == orig_c
        print("  ✓ /api/evotrap/unlock-folder auto-unlocked paid booking byte-for-byte!")

        # 12f: /api/evotrap/bookings rejects unauthenticated & scopes to logged-in studio
        h_unauth = MockHandler()
        h_unauth.handle_evotrap_bookings()
        assert h_unauth.status == 401, f"Expected 401 for unauthenticated /api/evotrap/bookings, got {h_unauth.status}"

        creator_token = server.create_session_token("usr-creator-1", "creator")
        h_creator = MockHandler(headers={"Authorization": f"Bearer {creator_token}"})
        h_creator.handle_evotrap_bookings()
        assert h_creator.status == 403, f"Expected 403 for creator /api/evotrap/bookings, got {h_creator.status}"

        h_stu1 = MockHandler(headers={"Authorization": f"Bearer {stu1_token}"})
        h_stu1.handle_evotrap_bookings()
        assert h_stu1.status == 200
        stu1_bks = h_stu1.data.get("bookings", [])
        assert len(stu1_bks) >= 1 and all(b["studio_id"] == "stu-1" for b in stu1_bks), "Studio 1 must only see its own bookings"

        admin_token = server.create_session_token("usr-admin-1", "admin")
        h_admin = MockHandler(headers={"Authorization": f"Bearer {admin_token}"})
        h_admin.handle_evotrap_bookings()
        assert h_admin.status == 200
        admin_bks = h_admin.data.get("bookings", [])
        assert len(admin_bks) >= len(stu1_bks)
        print("  ✓ /api/evotrap/bookings rejected unauthenticated (401), creator (403), and scoped to studio!")

    finally:
        shutil.rmtree(temp_root, ignore_errors=True)

    print("\n" + "=" * 70)
    print("ALL EVOTRAP V2 TESTS PASSED (100% NON-DESTRUCTIVE AES-256-GCM VERIFIED)")
    print("=" * 70)


if __name__ == "__main__":
    run_tests()
