# References — prior art

## Direct ancestor
- Rivest, R. L. "Chaffing and Winnowing: Confidentiality without Encryption."
  CryptoBytes, Summer 1998; online 18 March 1998.
  https://people.csail.mit.edu/rivest/pubs/Riv98a.pdf
  Key separates wheat from chaff; confidentiality without encryption.
  Our scheme applies this model to audio dynamics windows: keyed window
  selection + chaff crossings; detection possible, decoding key-bound.

## Nearest neighbor (distinguish)
- "A multi-threshold based audio steganography scheme." ScienceDirect.
  https://www.sciencedirect.com/science/article/abs/pii/S2214212615000034
  Thresholds select WHICH samples receive LSB embedding, bounding
  per-sample error. Ours differs: the threshold crossing IS the bit;
  no LSB payload.

## Surveys / taxonomy (dynamics embedding absent)
- "Audio Steganography Techniques: A Survey." Springer, 2018.
  https://www.researchgate.net/publication/320124080_Audio_Steganography_Techniques_A_Survey
  Taxonomy: LSB, parity coding, echo hiding, phase coding, spread
  spectrum, transform/compressed/coded domain. Window-dynamics /
  threshold-crossing embedding does not appear.
- "A Survey on Digital Audio Steganography Techniques Used for Secure
  Transmission of Data." IJEDR 3(4), 2015.
  https://rjwave.org/ijedr/papers/IJEDR1504034.pdf
- Arora & Anand, "Survey for Steganography on Techniques of Audio Files."
  IJCSIT 5(3), 2014, 3871-3872.
  http://www.ijcsit.com/docs/Volume%205/vol5issue03/ijcsit20140503266.pdf

## Adjacent robustness ideas
- Psychoacoustic / masking-model hiding: bits placed where codec masking
  says inaudible, surviving MP3 by design. Our weak differential mode
  survives MP3 320k by margin arithmetic instead (~1-1.5 dB ratio vs
  codec peak error), measured 8/8 + 6/6 other-artist carriers.
- Phase coding / spread spectrum: low-rate, lossy-surviving, spectrum-
  visible. Contrast capacity/audibility/detection tradeoffs in paper.

## Square root law, pooled steganalysis, and bag gain

These are the prior theoretical/empirical results against which the
measured AUC-vs-framed-rate equations in
`PARABOLIC-EQUATIONS-2026-12-18.md` should be read. Notation warning:
in this literature, beta usually denotes embedding/change rate; in our
per-file fits, beta denotes the fitted power-law exponent. They are not
the same variable.

- Ker, A. D. "Batch Steganography and Pooled Steganalysis."
  *Information Hiding*, 8th International Workshop, LNCS 4437,
  Springer, 2006, pp. 265-281.
  https://doi.org/10.1007/978-3-540-74124-4_18
  Pooling evidence across a batch of covers makes weak per-cover
  signal detectable in aggregate; secure capacity grows only as the
  square root of the number of covers in the stated model. This is
  the direct ancestor of our album-5 adversary: segment stealth is
  necessary, aggregation is binding.
- Filler, T., Ker, A. D., and Fridrich, J. "The Square Root Law of
  Steganographic Capacity for Markov Covers." *Media Forensics and
  Security XI*, Proc. SPIE 7254, 725408, 2009.
  https://doi.org/10.1117/12.805911
  Formal square-root law for imperfect stegosystems with stationary
  Markov covers and mutually independent embedding changes: payload
  growing slower than sqrt(n) is asymptotically epsilon-secure,
  payload of order sqrt(n) has fixed nonzero detectability, and
  faster growth is eventually detected.
- Filler, T., and Fridrich, J. "Fisher Information Determines
  Capacity of epsilon-Secure Steganography." *Information Hiding*,
  11th International Conference, LNCS 5806, Springer, 2009,
  pp. 31-47.
  https://doi.org/10.1007/978-3-642-04431-1_3
  The coefficient is not universal: Fisher information rate I sets
  the root rate, approximately r ~ 1/sqrt(I). In our fits, scheme
  and per-file alpha coefficients play the analogous role: they
  absorb embedding geometry, adversary efficiency, and carrier
  dynamics.
- Ker, A. D., Bas, P., Bohme, R., Cogranne, R., Craver, S.,
  Filler, T., Fridrich, J., and Pevny, T. "Moving Steganography
  and Steganalysis from the Laboratory into the Real World."
  *Proceedings of the 1st ACM Workshop on Information Hiding and
  Multimedia Security*, ACM, 2013, pp. 45-58.
  https://doi.org/10.1145/2482513.2482965
  Accessible statement of the Fisher-information form: fixed
  detectability requires n*beta^2 (times I) to remain constant,
  where n is cover size and beta is embedding rate, so total secure
  payload n*beta scales as sqrt(n).
- Ker, A. D. "The Square Root Law of Steganography: Bringing
  Theory Closer to Practice." *Proceedings of the 5th ACM Workshop
  on Information Hiding and Multimedia Security*, ACM, 2017,
  pp. 33-44.
  https://doi.org/10.1145/3082031.3083235
  Extends the law toward practical digital-media covers, including
  Markov random fields / inhomogeneous models, and discusses
  adaptive embedding. Relevant because music carriers are neither
  iid nor stationary; the exponent/shape is the robust part, the
  coefficient is cover- and scheme-specific.
- Dworetzky, E., and Fridrich, J. "Explaining the Bag Gain in
  Batch Steganography." *IEEE Transactions on Information
  Forensics and Security* 18, 2023, pp. 3031-3043.
  https://doi.org/10.1109/TIFS.2023.3267667
  At fixed positive communication rate, pooled detectability can
  initially decrease as bag size grows (bag gain), then level off
  and eventually increase as the square root law engages. This is
  the literature analogue of our dilution discount followed by
  album-aggregation break: spreading helps until pooled evidence
  accumulates.

Mapping to our measurements: single-lane dynamics per-file exponents
beta ~= 0.48-0.49 (darthvader/fix32), width ~= 0.61, per-channel
~= 0.64-0.68, for excess AUC vs framed bits/min. The near-1/2
exponent and album-first break are consistent with the square-root
law family, but the fitted exponent is an empirical AUC-response
exponent at fixed carrier/window, not a direct restatement of the
theorem's payload-vs-cover-size scaling. Coefficients (alpha/a and
their per-file SD) are Fisher/root-rate-like quantities: scheme-,
adversary-, and carrier-specific, not universal constants.

## Notes for writing
- Novelty claim (careful): keyed winnow-and-chaff over exact dynamics
  thresholds / adjacent-window peak ratios, encode-after-mastering,
  mode-follows-adversary tradeoff measured across corpus.
- Steganalysis honesty: differential strong AUC 1.000 (center hole);
  threshold strong 0.754 stealthiest. Detection != decoding.
