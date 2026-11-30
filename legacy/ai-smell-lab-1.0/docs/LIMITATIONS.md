# Limitations — read before trusting any result

1. **The molecular model is a baseline, not OpenPOM's MPNN.** The original
   OpenPOM graph neural network needs DeepChem/DGL/torch-CUDA and its published
   checkpoint here is only a 133-byte Git LFS pointer, not a real checkpoint.
   This app uses a Morgan-fingerprint + LogisticRegression baseline trained on
   the same dataset. It is labelled as such in the UI, model card, and code.
2. **Scores are not probabilities.** Molecular outputs are sigmoid(decision
   function) scores; they saturate near 0/1 and are not calibrated. Nose
   "scores" are Random Forest vote shares, also not calibrated probabilities.
3. **The electronic nose is simulated.** Eight virtual channels with hand-set
   sensitivities, Gaussian noise (σ=0.05) and simulated humidity (30–70%).
   It is not eight validated physical gas sensors, and synthetic test accuracy
   (**0.8083**) does not demonstrate any real-world accuracy.
4. **Sample weights are illustrative**, not experimentally measured compositions.
   Mixture aggregation is a transparent weighted mean of per-ingredient scores.
5. **Rare odor labels are weakly learned.** Some labels have <50 positives in
   4,983 molecules; per-label performance varies widely (macro PR-AUC 0.294
   reflects this class imbalance).
6. **Six-class nose only.** The classifier can only return the six trained
   smells; it has no "unknown" class for unseen smells (a real deployment
   should add one — see HARDWARE_GUIDE.md).
7. **No real-sensor validation has been performed.** Any claim of physical
   e-nose performance would require real labelled recordings.

8. **One sniff is noisy — repeat it.** A single simulated sniff is right
   only ~84% of the time (304/360 in 60 fresh trials per sample). Sniffing
   5 times and averaging the 8-channel readings before classifying raises
   that to ~93% (335/360); the app's "Sniff ×5 (averaged)" button does
   this. Vanilla stays the weakest even averaged (42/60), so a Vanilla
   result from one sniff should not be trusted on its own.
