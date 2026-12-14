#!/usr/bin/env python3
"""Curate tpl-OxfordMM0 (Oxford-MM-0) for TemplateFlow 2.0.

Downloads or reads cached official Oxford-MM-0 NIfTI volumes from the FMRIB
GitLab repository (pinned commit 0e5c8784bc0e433899828714a9dd1fb52e31ad01;
also archived at https://doi.org/10.17605/OSF.IO/S9GE4), verifies SHA-256
checksums, reorients images from LAS to RAS+ without interpolation, derives
the verified binary brain mask (T1_brain_mask_average >= 0.5, identical to
OMM-0_T2_FLAIR_brain > 0), and writes TemplateFlow 2.0 metadata, sidecars,
LICENSE, README.md, and CHANGES.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import tempfile
import urllib.request
from pathlib import Path

import nibabel as nib
import numpy as np

UPSTREAM_COMMIT = "0e5c8784bc0e433899828714a9dd1fb52e31ad01"
UPSTREAM_BASE = (
    f"https://git.fmrib.ox.ac.uk/fsl/oxford-mm-templates/-/raw/{UPSTREAM_COMMIT}"
)
CC_BY_SA_40_URL = "https://creativecommons.org/licenses/by-sa/4.0/legalcode.txt"

SOURCE_FILES: list[dict] = [
    {
        "src": "Oxford-MM-0/OMM-0_T1_head.nii.gz",
        "sha256": "307dbb807da40488a0b35038b9c45b5cb4fe764d813e14fb7f6c30218f5be207",
        "dst": "tpl-OxfordMM0_res-1_T1w.nii.gz",
        "sidecar": {
            "Description": (
                "Whole-head T1-weighted multimodal template (Oxford-MM-0) built from "
                "713 UK Biobank participants uniformly sampled across ages 45 to 81 years "
                "(50% female, 50% male) and rigidly aligned to MNI space."
            ),
            "SkullStripped": False,
        },
    },
    {
        "src": "Oxford-MM-0/OMM-0_T1_brain.nii.gz",
        "sha256": "5ce929d0d2fb7eeb86a19fd25bb6d293c5b86892b3a3ff8743d25ea146560c84",
        "dst": "tpl-OxfordMM0_res-1_desc-brain_T1w.nii.gz",
        "sidecar": {
            "Description": "Brain-extracted T1-weighted multimodal template (Oxford-MM-0).",
            "SkullStripped": True,
        },
    },
    {
        "src": "Oxford-MM-0/OMM-0_T1_head_clamped.nii.gz",
        "sha256": "ef347b3da973ed69395cba8c6fb45f080697d2e54af3f22a719866fc2bf850b5",
        "dst": "tpl-OxfordMM0_res-1_desc-clamped_T1w.nii.gz",
        "sidecar": {
            "Description": (
                "Whole-head T1-weighted multimodal template (Oxford-MM-0) with high "
                "intensities in the skull clamped."
            ),
            "SkullStripped": False,
        },
    },
    {
        "src": "Oxford-MM-0/OMM-0_T1_brain_clamped.nii.gz",
        "sha256": "5664698b611cefb5a9fe663bea7033216f41e120d772e36a02ecdef083edd0d6",
        "dst": "tpl-OxfordMM0_res-1_desc-brainClamped_T1w.nii.gz",
        "sidecar": {
            "Description": (
                "Brain-extracted T1-weighted multimodal template (Oxford-MM-0) derived "
                "from the skull-clamped whole-head T1w volume."
            ),
            "SkullStripped": True,
        },
    },
    {
        "src": "Oxford-MM-0/OMM-0_T2_FLAIR_head.nii.gz",
        "sha256": "5926e776c62cc17602c9c8b286d57da786520f33a5593e4b537e652bcc9d3354",
        "dst": "tpl-OxfordMM0_res-1_FLAIR.nii.gz",
        "sidecar": {
            "Description": (
                "Whole-head T2-FLAIR multimodal template (Oxford-MM-0) co-registered "
                "with T1w and DTI modalities via MMORF."
            ),
            "SkullStripped": False,
        },
    },
    {
        "src": "Oxford-MM-0/OMM-0_T2_FLAIR_brain.nii.gz",
        "sha256": "42726453b21f032fa64495956fe2938b3d86b48202bb74cb20d24ef4240b1831",
        "dst": "tpl-OxfordMM0_res-1_desc-brain_FLAIR.nii.gz",
        "sidecar": {
            "Description": (
                "Brain-extracted T2-FLAIR multimodal template (Oxford-MM-0), masked "
                "from the whole-head FLAIR template at average brain probability >= 0.5."
            ),
            "SkullStripped": True,
        },
    },
    {
        "src": "Oxford-MM-0/OMM-0_DTI_FA.nii.gz",
        "sha256": "159bd6f1db1370e2ef6324bc110bb2c6f1899b372a2461ed30406d676874f3f4",
        "dst": "tpl-OxfordMM0_res-1_FA.nii.gz",
        "sidecar": {
            "Description": (
                "Fractional anisotropy (FA) map derived from the Oxford-MM-0 DTI tensor "
                "template (unitless values in [0, 1])."
            ),
            "Units": "unitless",
        },
    },
    {
        "src": "Oxford-MM-0/OMM-0_DTI_MD.nii.gz",
        "sha256": "8b78b417cae86b71d45145be0c52567b6ef4cd21e09daeb8f7ed72f981fffcb7",
        "dst": "tpl-OxfordMM0_res-1_MD.nii.gz",
        "sidecar": {
            "Description": (
                "Mean diffusivity (MD) map derived from the Oxford-MM-0 DTI tensor template."
            ),
            "Units": "mm^2/s",
        },
    },
    {
        "src": "Oxford-MM-0/OMM-0_T1_brain_mask_average.nii.gz",
        "sha256": "c2fb6e6b24db0309cb386333702874a738da4595796c5ff55b16e7dd4c2d7f6b",
        "dst": "tpl-OxfordMM0_res-1_label-brain_probseg.nii.gz",
        "sidecar": {
            "Description": (
                "Continuous average T1 brain mask across the 713 UK Biobank participants "
                "in Oxford-MM-0 space (voxel probabilities in [0, 1])."
            ),
        },
    },
    {
        "src": "Oxford-MM-0/OMM-0_DTI_mask.nii.gz",
        "sha256": "de13d7a3d481ab732ac280c66fc6ae1c738c99b3d97f5d74d843531f5d1112fd",
        "dst": "tpl-OxfordMM0_res-1_label-DTIbrain_probseg.nii.gz",
        "sidecar": {
            "Description": (
                "Weighted DTI brain mask for tensor registration with MMORF "
                "(--mask_ref_tensor). Values lie in [0.0, 1.0] to reduce the effect of "
                "edge noise around the brain during registration (a registration weight "
                "map rather than a strict tissue probability)."
            ),
        },
    },
]

README_TEXT = """# Oxford-MM-0 (OMM-0) Multimodal MRI Brain Template

## Overview

Oxford-MM-0 (`tpl-OxfordMM0`) is version 0 of the Oxford multimodal MRI brain template,
built from **713 UK Biobank participants** uniformly sampled across ages **45 to 81
years** (50% female, 50% male) at 1 mm isotropic resolution (Arthofer et al., 2021;
Arthofer et al., 2024). The template provides co-registered T1-weighted, T2-FLAIR, and
diffusion tensor imaging (DTI) volumes for middle-aged and older adults.

The template was **rigidly** aligned to MNI space (`MNI152NLin6Asym`) rather than
affinely scaled, preserving the population's true average brain shape and size. Users
who prefer the updated non-defaced version focused on ages 50–55 years with improved
EPI-to-T1 registration should also consider `tpl-OxfordMM1`.

## Construction Summary

- **Sample:** 713 UK Biobank adults, 45–81 years old, 50% female and 50% male.
- **Modalities:** Whole-head and brain-extracted T1w (including skull-clamped variants),
  T2-FLAIR, and DTI scalar maps (`FA`, `MD`) aligned jointly via MMORF.
- **Coordinate grid:** Reoriented from upstream LAS to TemplateFlow standard RAS+ without
  interpolation (`shape = [182, 218, 182]`, `zooms = [1.0, 1.0, 1.0]` mm,
  `origin = [-91.0, -126.0, -72.0]` mm). World coordinates are preserved identically.
  Anatomical scalar volumes (`T1w`, `FLAIR`, `FA`) are stored as scaled `int16`
  (`scl_slope`/`scl_inter`, relative quantization error <= `1.5e-5`, exact `0.0`
  background preserved including on `FLAIR` via `scl_inter = 0.0`) to comply with
  TemplateFlow `TF709`; `MD` and `probseg` maps retain full `float32` precision, and
  `desc-brain_mask` is unscaled `uint8`.

## Included Files

- `tpl-OxfordMM0_res-1_T1w.nii.gz`, `desc-brain_T1w.nii.gz`, `desc-clamped_T1w.nii.gz`,
  and `desc-brainClamped_T1w.nii.gz`: Standard and skull-clamped T1-weighted templates.
- `tpl-OxfordMM0_res-1_FLAIR.nii.gz` and `desc-brain_FLAIR.nii.gz`: Whole-head and
  brain-extracted T2-FLAIR templates.
- `tpl-OxfordMM0_res-1_FA.nii.gz` and `MD.nii.gz`: Fractional anisotropy (unitless) and
  mean diffusivity (`mm^2/s`) maps.
- `tpl-OxfordMM0_res-1_desc-brain_mask.nii.gz`: Binary brain mask (`uint8`, unscaled),
  derived deterministically as `OMM-0_T1_brain_mask_average >= 0.5`. Verification shows
  0 differing voxels across all 7,221,032 voxels compared to `OMM-0_T2_FLAIR_brain > 0`,
  and `OMM-0_T2_FLAIR_brain` equals `OMM-0_T2_FLAIR_head * mask` exactly.
- `tpl-OxfordMM0_res-1_label-brain_probseg.nii.gz`: Continuous `[0, 1]` average T1 brain
  probability mask across the 713 subjects.
- `tpl-OxfordMM0_res-1_label-DTIbrain_probseg.nii.gz`: Continuous `[0, 1]` MMORF weighted
  DTI brain mask (`--mask_ref_tensor`).

## Omitted Upstream Files

The upstream repository (`https://git.fmrib.ox.ac.uk/fsl/oxford-mm-templates`, commit
`0e5c8784bc0e433899828714a9dd1fb52e31ad01`, and OSF `https://doi.org/10.17605/OSF.IO/S9GE4`)
also distributes files omitted from this TemplateFlow 2.0 package:

- `OMM-0_T1_brain_mask_weighted.nii.gz`: Two-level MMORF scalar registration weight map
  with voxel values `{0.3944695, 3.155756}` (ratio 8:1). Because its values lie outside
  `[0, 1]` and are non-integer, it is neither a valid BIDS `probseg` (`TF703`) nor a
  binary `mask` (`TF715`), and is omitted rather than silently rescaled.
- DTI tensor and eigensystem volumes: `OMM-0_DTI_tensor.nii.gz`, `OMM-0_DTI_L1..L3.nii.gz`,
  `OMM-0_DTI_V1..V3.nii.gz`, and `OMM-0_DTI_MO.nii.gz` (no TemplateFlow 2.0 suffixes).

## License and Citation

Copyright (c) 2023 University of Oxford. Released under Creative Commons
Attribution-ShareAlike 4.0 International (`CC-BY-SA-4.0`), as declared in upstream
`license.txt` on GitLab and OSF `s9ge4`.

Please cite:

- Arthofer C, Smith SM, Jenkinson M, Andersson J, Lange F (2021). *Multimodal MRI
  template construction from UK Biobank: Oxford-MM-0.* Organisation for Human Brain
  Mapping (OHBM).
- Arthofer C, Smith SM, Douaud G, Bartsch A, Alfaro-Almagro F, Andersson J, Lange FJ
  (2024). *Internally consistent and fully unbiased multimodal MRI brain template
  construction from UK Biobank: Oxford-MM.* Imaging Neuroscience, 2.
  https://doi.org/10.1162/imag_a_00361
- Oxford-MM Templates OSF Archive: https://doi.org/10.17605/OSF.IO/S9GE4
"""

CHANGES_TEXT = """1.0.0 2026-12-14
  - Initial TemplateFlow 2.0.0 curation of Oxford-MM-0 (OMM-0) from official FMRIB
    GitLab commit 0e5c8784bc0e433899828714a9dd1fb52e31ad01 (OSF 10.17605/OSF.IO/S9GE4).
  - Reoriented 10 upstream NIfTI volumes from LAS to RAS+ without interpolation.
  - Stored T1w, FLAIR, and FA volumes as scaled int16 (TF709) while preserving exact 0.0
    background (using scl_inter = 0.0 on FLAIR) and full float32 on MD and probseg maps.
  - Derived verified unscaled uint8 binary brain mask (T1_brain_mask_average >= 0.5,
    matching OMM-0_T2_FLAIR_brain > 0 identically) for NiPreps / fMRIPrep compatibility.
  - Added BIDS 1.11 / TemplateFlow 2.0.0 metadata, sidecars, LICENSE, and README.md.
"""


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_file(rel_path: str, cache_dir: Path) -> Path:
    local = cache_dir / rel_path
    if local.exists() and local.stat().st_size > 1000:
        return local
    local.parent.mkdir(parents=True, exist_ok=True)
    url = f"{UPSTREAM_BASE}/{rel_path}"
    print(f"Downloading {url} ...")
    tmp = local.with_suffix(local.suffix + ".part")
    urllib.request.urlretrieve(url, tmp)
    os.replace(tmp, local)
    return local


SCALED_INT16_SUFFIXES = ("_T1w.nii.gz", "_FLAIR.nii.gz", "_FA.nii.gz")


def save_ras_image(
    img: nib.Nifti1Image, dst_path: Path, scaled_int16: bool = False
) -> nib.Nifti1Image:
    affine = img.affine.copy()
    data = np.asanyarray(img.dataobj)
    ornt = nib.orientations.io_orientation(affine)
    transform = nib.orientations.ornt_transform(ornt, nib.orientations.axcodes2ornt("RAS"))
    ras_data = nib.orientations.apply_orientation(data, transform)
    ras_affine = affine @ nib.orientations.inv_ornt_aff(transform, img.shape)

    _, scode = img.header.get_sform(coded=True)
    _, qcode = img.header.get_qform(coded=True)
    code = int(scode or qcode or 4)

    hdr = img.header.copy()
    hdr.set_xyzt_units(xyz="mm", t="sec")
    if scaled_int16:
        arr = np.asarray(ras_data, dtype=np.float32)
        dmin, dmax = float(arr.min()), float(arr.max())
        hdr.set_data_dtype(np.int16)
        if dmin < 0.0 < dmax:
            # Keep scl_inter = 0 so zero background voxels map to exact 0.0
            slope = float(np.float32(max(abs(dmin), abs(dmax)) / 32767.0))
            qdata = np.clip(np.rint(arr / slope), -32767, 32767).astype(np.int16)
            hdr.set_data_shape(qdata.shape)
            hdr.set_sform(ras_affine, code)
            hdr.set_qform(ras_affine, code)
            hdr.set_slope_inter(slope, 0.0)
            hdr.set_data_offset(352)
            with gzip.open(dst_path, "wb") as gz:
                hdr.write_to(gz)
                gz.write(np.asfortranarray(qdata).astype(hdr.get_data_dtype()).tobytes(order="F"))
        else:
            hdr.set_slope_inter(np.nan, np.nan)
            out = nib.Nifti1Image(arr, ras_affine, hdr)
            out.header.set_sform(ras_affine, code)
            out.header.set_qform(ras_affine, code)
            out.to_filename(dst_path)
    else:
        hdr.set_data_dtype(np.dtype(ras_data.dtype))
        hdr.set_slope_inter(np.nan, np.nan)
        out = nib.Nifti1Image(ras_data, ras_affine, hdr)
        out.header.set_sform(ras_affine, code)
        out.header.set_qform(ras_affine, code)
        out.to_filename(dst_path)

    reloaded = nib.load(dst_path)
    if scaled_int16:
        rdata = np.asanyarray(reloaded.dataobj, dtype=np.float32)
        arr = np.asarray(ras_data, dtype=np.float32)
        if np.any(arr == 0.0) and not np.all(rdata[arr == 0.0] == 0.0):
            raise RuntimeError(f"Zero background shifted on {dst_path.name}")
    return reloaded


def to_ras_image(img: nib.Nifti1Image) -> nib.Nifti1Image:
    affine = img.affine.copy()
    data = np.asanyarray(img.dataobj)
    ornt = nib.orientations.io_orientation(affine)
    transform = nib.orientations.ornt_transform(ornt, nib.orientations.axcodes2ornt("RAS"))
    ras_data = nib.orientations.apply_orientation(data, transform)
    ras_affine = affine @ nib.orientations.inv_ornt_aff(transform, img.shape)
    hdr = img.header.copy()
    hdr.set_data_dtype(np.dtype(ras_data.dtype))
    hdr.set_slope_inter(np.nan, np.nan)
    hdr.set_xyzt_units(xyz="mm", t="sec")
    out = nib.Nifti1Image(ras_data, ras_affine, hdr)
    _, scode = img.header.get_sform(coded=True)
    _, qcode = img.header.get_qform(coded=True)
    code = int(scode or qcode or 4)
    out.header.set_sform(ras_affine, code)
    out.header.set_qform(ras_affine, code)
    return out


def dump_json(obj: dict) -> str:
    return json.dumps(obj, indent=2) + "\n"


def load_license_body(license_text_path: Path | None) -> str:
    if license_text_path is not None and license_text_path.exists():
        return license_text_path.read_text(encoding="utf-8").strip()
    with urllib.request.urlopen(CC_BY_SA_40_URL, timeout=30) as resp:
        return resp.read().decode("utf-8").strip()


def curate(out_dir: Path, cache_dir: Path, license_text_path: Path | None) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    grids: list[dict] = []
    cached_paths: dict[str, Path] = {}

    for spec in SOURCE_FILES:
        src_path = fetch_file(spec["src"], cache_dir)
        actual_sha = sha256_file(src_path)
        if actual_sha != spec["sha256"]:
            raise RuntimeError(
                f"SHA-256 mismatch for {spec['src']}: expected {spec['sha256']}, got {actual_sha}"
            )
        cached_paths[spec["src"]] = src_path

        img = nib.load(src_path)
        use_scaled_int16 = spec["dst"].endswith(SCALED_INT16_SUFFIXES)
        dst_path = out_dir / spec["dst"]
        ras_img = save_ras_image(img, dst_path, scaled_int16=use_scaled_int16)

        grids.append(
            {
                "zooms": [round(float(z), 6) for z in ras_img.header.get_zooms()[:3]],
                "shape": [int(n) for n in ras_img.shape[:3]],
                "origin": [round(float(o), 6) for o in ras_img.affine[:3, 3]],
            }
        )

        sidecar = dict(spec["sidecar"])
        sidecar.update(
            {
                "SourceFile": spec["src"],
                "SourceURL": f"{UPSTREAM_BASE}/{spec['src']}",
                "SourceSHA256": spec["sha256"],
                "SpatialReference": (
                    "Rigidly aligned to MNI152NLin6Asym (preserving UK Biobank average "
                    "brain size and shape)."
                ),
                "Orientation": "RAS+ (reoriented from upstream LAS without interpolation).",
            }
        )
        sidecar_path = out_dir / spec["dst"].replace(".nii.gz", ".json")
        sidecar_path.write_text(dump_json(sidecar), encoding="utf-8")

    # Derive verified binary brain mask (T1_brain_mask_average >= 0.5 == T2_FLAIR_brain > 0)
    fl_head_ras = to_ras_image(
        nib.load(cached_paths["Oxford-MM-0/OMM-0_T2_FLAIR_head.nii.gz"])
    )
    fl_brain_ras = to_ras_image(
        nib.load(cached_paths["Oxford-MM-0/OMM-0_T2_FLAIR_brain.nii.gz"])
    )
    t1_prob_ras = to_ras_image(
        nib.load(cached_paths["Oxford-MM-0/OMM-0_T1_brain_mask_average.nii.gz"])
    )
    prob_data = np.asanyarray(t1_prob_ras.dataobj)
    fl_brain_data = np.asanyarray(fl_brain_ras.dataobj)
    fl_head_data = np.asanyarray(fl_head_ras.dataobj)

    mask_bool = prob_data >= 0.5
    if not np.array_equal(mask_bool, fl_brain_data > 0):
        diff = int(np.sum(mask_bool != (fl_brain_data > 0)))
        raise RuntimeError(
            f"Derived brain mask differs from OMM-0_T2_FLAIR_brain > 0 in {diff} voxels"
        )
    if float(np.max(np.abs(fl_brain_data - fl_head_data * mask_bool))) != 0.0:
        raise RuntimeError(
            "OMM-0_T2_FLAIR_brain does not equal OMM-0_T2_FLAIR_head * mask exactly"
        )

    mask_data = mask_bool.astype(np.uint8)
    mask_hdr = t1_prob_ras.header.copy()
    mask_hdr.set_data_dtype(np.uint8)
    mask_hdr.set_slope_inter(np.nan, np.nan)
    mask_hdr.set_xyzt_units(xyz="mm", t="sec")
    mask_img = nib.Nifti1Image(mask_data, t1_prob_ras.affine.copy(), mask_hdr)
    mask_img.header.set_sform(t1_prob_ras.affine, 4)
    mask_img.header.set_qform(t1_prob_ras.affine, 4)
    mask_img.to_filename(out_dir / "tpl-OxfordMM0_res-1_desc-brain_mask.nii.gz")

    mask_sidecar = {
        "Description": (
            "Binary brain mask derived from tpl-OxfordMM0_res-1_label-brain_probseg.nii.gz "
            "at threshold >= 0.5. Matches OMM-0_T2_FLAIR_brain.nii.gz > 0 with 0 differing "
            "voxels across the entire volume and reproduces OMM-0_T2_FLAIR_brain exactly "
            "when applied to OMM-0_T2_FLAIR_head."
        ),
        "DerivedFrom": [
            "tpl-OxfordMM0_res-1_label-brain_probseg.nii.gz",
            "tpl-OxfordMM0_res-1_desc-brain_FLAIR.nii.gz",
        ],
        "DerivationRule": "OMM-0_T1_brain_mask_average >= 0.5 (uint8, unscaled)",
        "SpatialReference": (
            "Rigidly aligned to MNI152NLin6Asym (preserving UK Biobank average "
            "brain size and shape)."
        ),
        "Orientation": "RAS+ (reoriented from upstream LAS without interpolation).",
    }
    (out_dir / "tpl-OxfordMM0_res-1_desc-brain_mask.json").write_text(
        dump_json(mask_sidecar), encoding="utf-8"
    )

    first_grid = grids[0]
    for g in grids[1:]:
        if g != first_grid:
            raise RuntimeError(f"Grid mismatch among volumes: {g} != {first_grid}")

    template_desc = {
        "Identifier": "OxfordMM0",
        "Name": "Oxford-MM-0 (OMM-0) Multimodal UK Biobank MRI Brain Template",
        "Description": (
            "Multimodal (T1w, T2-FLAIR, DTI) MRI brain template built from 713 UK Biobank "
            "participants aged 45-81 years and rigidly aligned to MNI space."
        ),
        "Authors": [
            "Arthofer C",
            "Smith SM",
            "Jenkinson M",
            "Andersson J",
            "Lange FJ",
        ],
        "License": "CC-BY-SA-4.0",
        "Species": "Homo sapiens",
        "Version": "0.0",
        "ReferencesAndLinks": [
            "https://doi.org/10.1162/imag_a_00361",
            "https://doi.org/10.17605/OSF.IO/S9GE4",
            "https://git.fmrib.ox.ac.uk/fsl/oxford-mm-templates",
            "https://open.win.ox.ac.uk/pages/fsl/oxford-mm-templates/",
        ],
        "HowToAcknowledge": (
            "Please cite Arthofer et al. (2021) OHBM, Arthofer et al. (2024) Imaging "
            "Neuroscience 2 (https://doi.org/10.1162/imag_a_00361), and the Oxford-MM "
            "OSF archive (https://doi.org/10.17605/OSF.IO/S9GE4)."
        ),
        "BIDSVersion": "1.11.0",
        "TemplateFlowVersion": "2.0.0",
        "res": {
            "1": first_grid,
        },
    }
    (out_dir / "template_description.json").write_text(
        dump_json(template_desc), encoding="utf-8"
    )

    license_body = load_license_body(license_text_path)
    license_text = (
        "SPDX-License-Identifier: CC-BY-SA-4.0\n\n"
        "Copyright (c) 2023 University of Oxford.\n"
        "Upstream notice: This work is licensed under a Creative Commons "
        "Attribution-ShareAlike 4.0 International License (CC BY-SA 4.0)\n"
        "http://creativecommons.org/licenses/by-sa/4.0/\n\n"
        f"{license_body}\n"
    )
    (out_dir / "LICENSE").write_text(license_text, encoding="utf-8")
    (out_dir / "README.md").write_text(README_TEXT.lstrip(), encoding="utf-8")
    (out_dir / "CHANGES").write_text(CHANGES_TEXT.lstrip(), encoding="utf-8")
    print(f"Curated tpl-OxfordMM0 cleanly into {out_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Target tpl-OxfordMM0 directory.",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=None,
        help="Directory holding cached upstream downloads (downloads if absent).",
    )
    parser.add_argument(
        "--license-text",
        type=Path,
        default=None,
        help="Optional local path to verbatim CC-BY-SA-4.0.txt legal text.",
    )
    args = parser.parse_args()

    if args.cache_dir is not None:
        curate(args.out_dir, args.cache_dir, args.license_text)
    else:
        with tempfile.TemporaryDirectory(prefix="oxford_mm0_") as tmpdir:
            curate(args.out_dir, Path(tmpdir), args.license_text)


if __name__ == "__main__":
    main()
