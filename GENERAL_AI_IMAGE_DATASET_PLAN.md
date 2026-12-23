# SecureX General AI-Image Dataset Plan

**Status: approval required — no images acquired, and no image is currently approved for training.**

This is a proposed curation plan, not a claim that the target dataset already exists. The repository's Phase B validation and locked-test images remain excluded from training, validation, and any new split. The existing local audit found zero training-eligible images. No downloads, training, or production changes were made for this proposal.

## Decision summary

The public AI-vs-genuine datasets reviewed below are not acceptable as training data based on the evidence currently available. Several have a hosting-repository MIT/Apache tag, but do not document image-level source rights, generator identity, or reliable labels. That hosting tag alone does not clear the underlying images.

Proposed build, subject to a separate rights review before acquisition:

1. **Genuine images:** curate a category-balanced subset from Open Images V7 only where the original image record and license can be verified. Accept only individual images whose grant permits the intended training and deployment, with attribution/source data retained. The dataset's own annotations/license do not automatically grant rights to each image.
2. **AI-generated images:** create a controlled corpus from at least five generator families after reviewing the applicable model/service terms, commercial-use conditions, and output rights for each. Retain generation records and generator/version identifiers. This is not a proposal to train on unverified web-scraped AI-art collections.
3. **Logos and trademarked content:** include only material whose copyright and trademark/publicity considerations have been reviewed. Favor synthetic fictional brands for AI samples; do not treat a public logo or a hosting license as a blanket clearance.
4. **No source is admitted** until individual eligibility, label, provenance, category, duplicate checks, and split grouping have passed review. If five suitable generator families or adequate licensed genuine images cannot be sourced, reduce scope or stop; do not relax the rights gate.

Open Images V7 is a candidate source for genuine photographs, people/portraits, objects/products, and scenes. Its official pages describe a large annotated image collection and support subset downloads. They do not establish that every underlying image is cleared for commercial model training. This proposal therefore requires per-image license verification and excludes records whose license, source, or attribution cannot be confirmed. Artwork/illustration coverage and usable logos must be measured from verified records, not inferred from total dataset size.

## Proposed target size (not yet acquired)

Target **30,000 images**: 15,000 AI-generated and 15,000 genuine, with 3,000 per class in each of five broad categories:

| Category | AI-generated target | Genuine target |
|---|---:|---:|
| Logos / graphic marks | 3,000 | 3,000 |
| Artwork / paintings | 3,000 | 3,000 |
| Illustrations | 3,000 | 3,000 |
| Photographs, products and landscapes | 3,000 | 3,000 |
| Portraits | 3,000 | 3,000 |
| **Total** | **15,000** | **15,000** |

These are balancing targets, not verified available counts. For a class/category with insufficient rights-cleared images, record the shortfall; do not pad it with unverified material.

### Split design

Provisional group-level allocation: 70% train (21,000), 15% validation (4,500), 15% new locked test (4,500). Allocate by original-source group and generator family before sampling:

- Keep all examples from a generator family in one split. Aim for at least three permitted generator families in train and distinct families in validation and the new locked test. If fewer than five usable families are available, the requested generator-disjoint test is not feasible and collection must continue.
- Keep genuine-image source groups disjoint across splits, including publisher/domain/photographer where identifiable. Group derivative copies, crops, and transformations with their source image.
- Balance category and label within each split. Do not use transformations to inflate the number of independent source images.
- Keep the original Phase B validation/calibration and locked-test data untouched and outside this proposed dataset. New test examples are not a replacement for the existing independent Phase B evaluations.

## Candidate sources reviewed

The companion `general_ai_dataset_rights.csv` records the evidence and disposition for each candidate. In brief:

- **Open Images V7:** conditional genuine-image candidate. The official project describes millions of annotated images and subset retrieval. Individual image rights/source/license must be checked before use; no category-specific admitted count is known yet.
- **COCO:** not admitted as-is. Its hosting/annotation terms do not by themselves clear Flickr-hosted source images. Require original image-level license/source evidence; category coverage alone is not rights approval.
- **ImageNet-1k:** excluded. Its access terms state non-commercial research/education use, and its image rights are not represented as cleared for commercial training.
- **Midjourney + ImageNet HF collection:** excluded. HF metadata reports 52,069 images and approximately 56.5 GB logical dataset size; README says AI images are Midjourney and human images are from ImageNet. No adequate image-level rights evidence, generator diversity, or broad source independence is established. Do not download.
- **Hemg AI-Generated-vs-Real collection:** excluded. HF metadata reports 152,710 examples, but the card says “More Information needed”; labels identify AiArtData versus RealArt, not a verified per-image generator or rights grant.
- **ABucket AI-generated-vs-real:** excluded pending evidence. HF metadata has an MIT tag and 30,072 entries, but its card exposes only an `image_path` feature and does not establish original image rights, label schema, sources, or generators.
- **Tigger-jpeg classifier collection:** excluded pending evidence. HF metadata has an Apache-2.0 tag, but its README contains only the tag; no source, label, generator, or underlying image-rights evidence was found.
- **ImageNet-derived hosted collections and other scraped collections:** not admitted unless their image-level rights and source lineage are documented independently of the host dataset license.

## AI image generation rights gate

There is no AI-output dataset in this proposal that can presently be declared cleared. Before generating or acquiring AI examples, record for each generator/model/version:

- the source model/service and its governing license/terms as of generation;
- whether commercial use is permitted and any revenue, attribution, use-policy, or redistribution conditions;
- whether generated outputs may be used to train another model;
- whether output ownership or rights are uncertain, and any applicable restrictions;
- exact prompt, generation date, model/version, seed and output hash where available.

Do not assume that an open weight license automatically licenses outputs or resolves rights in prompt-referenced people, brands, styles, or source works. If these checks cannot establish permission for the intended deployment, that generator is not eligible.

## Quality, duplicate and transformation controls

- Record original URL/repository identifier, creator/uploader where available, license URI/version, retrieval date, content hash, label evidence, category evidence, and rights decision per image.
- Verify AI label from generation records, not filenames or folder names. Verify genuine status from the source record; ambiguous examples are excluded.
- Compute exact SHA-256 hashes and perceptual hashes. Cluster near-duplicates before split allocation; keep each cluster within one split. Review flagged pairs manually.
- Remove embedded labels, generator marks, dataset-specific borders, and filename/metadata shortcuts where possible; retain a private provenance record and document any transformations.
- Balance resolution, aspect ratio, compression, screenshots, resizing, and blur across both labels. Apply transformations after source-group splitting, and keep transformed derivatives with their original.
- Run source/generator leakage checks and report excluded/unknown counts before training.

## Storage and CPU practicality

The 30,000-image target is a planning estimate only. At an assumed average of **0.5–2 MB per retained original**, raw images require approximately **15–60 GB**. Add roughly 10–20% for manifests, temporary downloads, and deduplication work; transformed copies should be generated on demand rather than stored. Actual storage must be recalculated from a small approved pilot before any large acquisition.

For the stated CPU / ~16 GB RAM environment, the training plan is to fine-tune a compact, suitable pretrained visual encoder/classification head with bounded batch sizes, mixed/low-precision only if supported and validated, and streamed or sharded loading. No large vision model should be trained from scratch. The encoder's model license and weights must independently pass review. CPU training time and peak RAM must be measured on the approved pilot before scaling.

## Approval gate and next actions

Before any large download or training:

1. Review this source shortlist and approve the intended commercial/non-commercial scope.
2. Approve only rights-cleared source records and generator terms; unresolved sources remain excluded.
3. Acquire a small pilot subset and populate `general_ai_dataset_manifest.csv` with actual per-image paths, labels, category, generator/source, rights decision, SHA-256, and group-disjoint split.
4. Verify license notices/attribution obligations, source links, labels, exact and perceptual duplicates, category counts, and split independence.
5. Present the measured pilot counts, storage, and unresolved rights questions for approval before expanding toward 30,000.

The manifest is intentionally header-only now: no image paths, hashes, per-image licenses, or splits can be asserted without acquiring and auditing actual records. The rights CSV is a source-level review ledger, not a license grant or a list of admitted images.

## Evidence reviewed

- Open Images V7 project overview: <https://storage.googleapis.com/openimages/web/index.html>
- Open Images subset download instructions: <https://storage.googleapis.com/openimages/web/download.html>
- Open Images dataset repository (project-code license; not a blanket image license): <https://github.com/openimages/dataset>
- COCO terms page: <https://cocodataset.org/#termsofuse>
- ImageNet-1k card/API metadata and access terms: <https://huggingface.co/datasets/ILSVRC/imagenet-1k>
- Midjourney/ImageNet hosted dataset card and README: <https://huggingface.co/datasets/ideepankarsharma2003/AIGeneratedImages_Midjourney>
- Hemg hosted dataset card and README: <https://huggingface.co/datasets/Hemg/AI-Generated-vs-Real-Images-Datasets>
- ABucket hosted dataset card and README: <https://huggingface.co/datasets/ABucket/ai-generated-images-vs-real-images>
- Tigger-jpeg hosted dataset card and README: <https://huggingface.co/datasets/Tigger-jpeg/ai-generated-images-classifier>
- CC BY 4.0 deed (permissive reuse still subject to attribution and other rights): <https://creativecommons.org/licenses/by/4.0/>
- CC BY 2.0 deed: <https://creativecommons.org/licenses/by/2.0/>

This is a technical screening, not legal advice. Ambiguous rights are treated as not approved.
