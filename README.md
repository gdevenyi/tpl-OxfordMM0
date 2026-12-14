# Oxford-MM-0 (OMM-0) Multimodal MRI Brain Template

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
