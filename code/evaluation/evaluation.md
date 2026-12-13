# Evaluation Report

- **Requests:** `marketing_requests.csv` (500 cases)
- **Predictions:** `output.csv`

## Executive Summary

| Metric | Result |
| --- | --- |
| Overall Pass Rate | **489/500** (97.8%) |
| Layer 1 Deterministic SQLite Audit Pass | **500/500** (100.0%) |
| Layer 2 LLM-as-a-Judge Pass (50 evaluated) | **39/50** (78.0%) |
| Avg Creative Grounding / A/B Rigor / Rationale / Overall (1–5) | `4.50` / `4.46` / `4.32` / `4.36` |

## Failure Taxonomy

| Category | Count |
| --- | ---: |
| `layer2:judge_fail` | 11 |

## Per-Case Verdicts

| Case ID | Overall | Layer 1 | Layer 2 | Details / Findings |
| --- | --- | --- | --- | --- |
| `case_36` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_37` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_38` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_41` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The audit confirms the creative edit (ad_147) significantly improved performance metrics while adhering to all guardrails. The rationale is fully supported by the provided A/B test data and campaign constraints. |
| `case_43` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_44` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_46` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_47` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_48` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_49` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_50` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_52` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_54` | **FAIL** | PASS | 3/5 (FAIL) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified the return-window eligibility but failed the mathematical projection; ad_42 (156 outcomes / 1453.08 spend * 71 budget = 7.62) yields more projected outcomes than ad_41 (108 outcomes / 1453.08 spend * 150 budget = 11.14 is incorrect, it should be 11.14 vs 7.62, but the agent's math logic was inconsistent with the provided data). |
| `case_55` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified the zero-outcome status for ad_46 and followed the account note to propose a creative test while maintaining budget compliance for the effective ad_47. |
| `case_57` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_58` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The audit correctly identifies that the newer ad (ad_184) has pending outcomes, justifying the continued use of the incumbent (ad_131) which has verified performance metrics. |
| `case_59` | **PASS** | PASS | 4/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified the higher net value ad, but the rationale contains a calculation inconsistency regarding the projected outcomes for ad_102. |
| `case_60` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_61` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_62` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_63` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_64` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_65` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_67` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_68` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_70` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_71` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_72` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_73` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_74` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_75` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_76` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_77` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_78` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_80` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_81` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_82` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_83` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_85` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_86` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_87` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_88` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_89` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_90` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_91` | **FAIL** | PASS | 2/5 (FAIL) | All SQLite/cap/as_of/citation checks passed. / L2: The agent failed to recommend a text-only A/B test as requested, incorrectly claiming the remaining $27 budget was insufficient for a $48 test. It also failed to provide the required justification criteria for switching variants. |
| `case_93` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_94` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_99` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified that delivery_2004 contained no usable outcome data and accurately performed a cost-efficiency analysis on the eligible scope_1111 to allocate the budget. |
| `case_100` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_101` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified the inventory constraint for Da Hong Pao and provided a compliant creative recommendation that adheres to all visual guidelines. |
| `case_102` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_103` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_106` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified the most efficient ad, adhered to the return rate guardrail, and provided a relevant, well-cited creative recommendation based on the peer ad. |
| `case_107` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_109` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_111` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_112` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_113` | **FAIL** | PASS | 3/5 (FAIL) | All SQLite/cap/as_of/citation checks passed. / L2: The agent failed to recommend specific text-only ad variants from the provided creative list for the A/B test. While the budget allocation and test logic are sound, the lack of creative grounding makes the plan incomplete. |
| `case_114` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_115` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_116` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_117` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_118` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_119` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_121` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_122` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_123` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_124` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_126` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_127` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_128` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_129` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified the performance threshold for ad_25 and adhered to the ad-limit constraints, providing a sound rationale for the partial budget allocation. |
| `case_131` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_132` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_133` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_134` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_135` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_138` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_139` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_140` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified the most efficient ad variant based on historical cost-per-outcome and verified that it meets the secondary failure rate guardrail. The allocation logic is sound and adheres to the provided budget constraints. |
| `case_141` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_142` | **FAIL** | PASS | 2/5 (FAIL) | All SQLite/cap/as_of/citation checks passed. / L2: The agent incorrectly identified delivery_2039 as a benchmark, despite it having zero outcomes, and failed to acknowledge that ad_128 performed better in the Midwest scope. The rationale ignores the specific instruction to use delivery_2039 as a reference extract while failing to provide a meaningful comparative analysis. |
| `case_143` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_145` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_147` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_148` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_149` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_150` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_151` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_152` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_153` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_155` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_156` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_157` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_158` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_160` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_161` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_162` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_164` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_165` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_166` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_168` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The audit confirms the agent correctly identified the zero-outcome status for ad_28 and followed the account note to propose a creative revision based on the successful ad_29. |
| `case_169` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_170` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_171` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_172` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_173` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_175` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_176` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_177` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_178` | **FAIL** | PASS | 3/5 (FAIL) | All SQLite/cap/as_of/citation checks passed. / L2: The agent failed to identify that ad_47 in scope_745 has a lower cost per outcome ($3.81) than ad_46 in scope_744 ($4.71), incorrectly prioritizing the latter. Additionally, the rationale ignores the superior efficiency of the ad_47/scope_745 combination. |
| `case_179` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The prediction correctly identifies the ad with the highest historical performance (ad_09) while strictly adhering to the secondary fulfillment rate constraint. |
| `case_180` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified the top-performing creative based on net contribution efficiency while strictly adhering to the secondary delivery rate guardrail. |
| `case_182` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_183` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified the only eligible scope with remaining budget and selected the highest-performing ad variant based on the specified net contribution metrics. |
| `case_184` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_188` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_189` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_190` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_191` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified the operational constraints for both scopes, accurately calculating the remaining spend based on the active ad limits and return rate eligibility. |
| `case_192` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_193` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_195` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_196` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_197` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_198` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified the most efficient ad variant (ad_81) based on historical cost-per-outcome data and correctly applied the budget to the only eligible scope. |
| `case_199` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_200` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_201` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_202` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_205` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_207` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_208` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_209` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_210` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_211` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_212` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_213` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_214` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_215` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_216` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The audit correctly identifies ad_195 as the superior performer based on cost-per-outcome and confirms compliance with the 'Samsung presents' teaser requirement. The proposed follow-up test is logically derived from the existing creative assets. |
| `case_217` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_218` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified the most cost-efficient creative (ad_81) that met the substitution rate guardrail and provided a clear, data-backed rationale. |
| `case_219` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_221` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_222` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_224` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_225` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_226` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_227` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_228` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_229` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_231` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_232` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_233` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_234` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_235` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_236` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_237` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_238` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_240` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_241` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_242` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_243` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_244` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_245` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_246` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_247` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_249` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_250` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_251` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_253` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_254` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified that only ad_128 met the performance threshold and adhered to the strict ad-level spend caps, resulting in a logical allocation. |
| `case_255` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_256` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified the top-performing creative (ad_86) based on cost-per-outcome and accurately allocated the remaining budget within the specified scope limits. |
| `case_257` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_258` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_260` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_261` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_263` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_264` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_265` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_266` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_267` | **FAIL** | PASS | 2/5 (FAIL) | All SQLite/cap/as_of/citation checks passed. / L2: The agent failed to address the requirement to use the 'cost and capacity' sizing guide message, which is explicitly present in ad_47 but not ad_46. It also ignored the instruction to recommend whether the sizing guide should show its audience more explicitly. |
| `case_268` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_270` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_272` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_273` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_274` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_275` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_276` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_277` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_281` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_282` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_283` | **FAIL** | PASS | 2/5 (FAIL) | All SQLite/cap/as_of/citation checks passed. / L2: The agent failed to address the Google Pixel engagement target question and did not provide the required peer creative suggestion. Additionally, the budget allocation logic ignores the provided $160 total budget constraint by referencing historical spend figures instead of planning future spend. |
| `case_285` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_287` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_288` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_289` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_290` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_291` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_293` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_294` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_295` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_296` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_297` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_298` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_299` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_300` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_302` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_303` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_304` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_305` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_306` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_307` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified the eligible ad blocks, applied the budget-to-outcome calculation formula accurately, and correctly projected the outcomes for the selected ad. |
| `case_308` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_309` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified that ad_38 is the only creative meeting the secondary constraint of an invalid estimate rate <= 8% within the specified scope. |
| `case_311` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_312` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_313` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_314` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_315` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_316` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_317` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_318` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_319` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_320` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_322` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_323` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_325` | **PASS** | PASS | 4/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified ad_46 as the most efficient performer within the eligible scope. However, it incorrectly cited delivery_2180 as a benchmark, as that delivery contained no outcome data. |
| `case_326` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_327` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_328` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_329` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_330` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_331` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_332` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_333` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_334` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_335` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_336` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_337` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_339` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_340` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_342` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_343` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_346` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_347` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_348` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_349` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_350` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_351` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_352` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_353` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_354` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_355` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_358` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_359` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_360` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified that ad_67 violated the secondary guardrail, leaving ad_68 as the only compliant choice for the budget allocation. |
| `case_361` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_362` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_364` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_365` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_366` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_367` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_370` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_371` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_372` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_374` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_375` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_376` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_377` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_378` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_379` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_380` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_382` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_383` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_384` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_385` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_386` | **FAIL** | PASS | 3/5 (FAIL) | All SQLite/cap/as_of/citation checks passed. / L2: The prediction correctly allocates the $140 budget but fails to address the user's request for a testing strategy for the second variant or the specific question regarding test-mode interaction timing. |
| `case_387` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_388` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_389` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_390` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_391` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_392` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_393` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_394` | **FAIL** | PASS | 3/5 (FAIL) | All SQLite/cap/as_of/citation checks passed. / L2: The prediction fails to account for the publisher's 4-second slot constraint, incorrectly citing a full-length video as the go-live asset. While the A/B test analysis is accurate, the recommendation ignores the specific ad-limit instructions provided in the case. |
| `case_395` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_396` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_397` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_398` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_399` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_400` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_401` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_402` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_404` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_406` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_407` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_408` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_409` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_411` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The analysis accurately identifies the performance lift from the copy change and provides a sound, data-backed recommendation for scaling the successful creative element. |
| `case_412` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The analysis correctly identifies ad_146 as the superior performer based on the A/B test data and confirms it meets all secondary guardrails. The rationale is data-driven and directly addresses the client's request for the next booking. |
| `case_413` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_414` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_415` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_416` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_417` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_418` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified the most efficient ad variant based on cost-per-outcome and verified that both scopes met the secondary guardrail requirements. |
| `case_419` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_421` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_422` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_423` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_424` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_425` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_426` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_427` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_429` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_430` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_431` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_432` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_433` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_434` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_435` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_436` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_437` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_438` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_440` | **PASS** | PASS | 4/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified the budget constraints and performed the required math, but the rationale contains a calculation error in the projection for ad_29 (138/447.08 * 64 = 19.7, which rounds down to 19, not 19.7). Despite this, the final decision to select ad_28 is correct based on the budget limit. |
| `case_441` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_442` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_443` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_444` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_446` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The plan correctly identifies the budget constraints and performance metrics, proposing a valid A/B test design that meets the $27/arm requirement. |
| `case_447` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_448` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_449` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_450` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_451` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_452` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_453` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_454` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_455` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_456` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_457` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_458` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_459` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_460` | **FAIL** | PASS | 3/5 (FAIL) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified the only eligible scope but failed to perform a valid efficiency comparison, incorrectly calculating ad_123 as more efficient than ad_124 when the data shows ad_124 has a higher net value per dollar. |
| `case_461` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_462` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_463` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_464` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_465` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_466` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_467` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_468` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_469` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_470` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_471` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The analysis correctly identifies that the treatment ad (ad_153) outperformed the control and meets all secondary guardrails. The recommendation to scale the winning creative is well-supported by the provided A/B test data. |
| `case_472` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_473` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The analysis correctly identifies the operational constraints for scope 951 and accurately allocates the remaining budget to the eligible scope 952. |
| `case_474` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_477` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_479` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_480` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_481` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_482` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_483` | **PASS** | PASS | 4/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified the most efficient ad variant based on historical performance data. While delivery 2282 was referenced as requested, it contained no outcome data, making it a poor benchmark for performance comparison. |
| `case_484` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_485` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_486` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_487` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_488` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_490` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_491` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_492` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_494` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_495` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_497` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified the most cost-efficient creative (ad_113) that met the secondary verification guardrail and provided a clear, data-backed rationale. |
| `case_498` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_499` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified the eligible scope and budget constraints, grounding the decision in the provided operational limits and performance metrics. |
| `case_500` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_501` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_502` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_503` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_505` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_507` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_510` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_512` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_513` | **PASS** | PASS | 4/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified the eligible ad based on cancellation rates but failed to recognize that ad_102 (the selected ad) also violates the creative requirement to show both matcha presentations, as it only features Da Hong Pao. |
| `case_514` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_515` | **FAIL** | PASS | 3/5 (FAIL) | All SQLite/cap/as_of/citation checks passed. / L2: The response fails to address the A/B test design for the parlour name variant and incorrectly concludes that $0 is available for next week despite the client explicitly asking how much can be allocated to support future purchases. |
| `case_516` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_517` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_518` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_519` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_520` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_521` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_522` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_523` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_525` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_526` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_528` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_529` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_531` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_532` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_533` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_534` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_535` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_536` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_537` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_538` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_539` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_541` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The analysis correctly identifies the incumbent's superior performance and provides a logical, evidence-based recommendation for future design iterations. |
| `case_542` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_543` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified the only eligible scope and selected the most efficient ad variant based on cost-per-outcome while verifying the secondary guardrail. |
| `case_544` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_545` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_546` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_547` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_548` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_550` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_551` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_552` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_553` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_554` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_555` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_556` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_557` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_559` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_561` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_562` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_565` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_567` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_568` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_569` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_570` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_571` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_572` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_573` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_574` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_575` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_576` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_577` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_578` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_579` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_580` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The agent correctly identified the substitution rate constraint as a hard guardrail, disqualifying the higher-performing ad_81 in favor of the compliant ad_82. |
| `case_581` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_582` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_584` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_585` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_586` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_587` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_588` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_589` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_590` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_591` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_592` | **PASS** | PASS | 5/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The plan correctly allocates budget to rollout regions, identifies a valid A/B test within the remaining balance, and adheres to all constraints including the minimum spend per arm. |
| `case_593` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_595` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_596` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_597` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_598` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_599` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_600` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_601` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_602` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_603` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_604` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_605` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_606` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_607` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_608` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_609` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_610` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_611` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_612` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_613` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_614` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_617` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_618` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_619` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_620` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_621` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_622` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_624` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_625` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_626` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_627` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_628` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_629` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_631` | **PASS** | PASS | 4/5 (PASS) | All SQLite/cap/as_of/citation checks passed. / L2: The allocation logic is sound and respects guardrails, though it fails to explicitly map the proposed creative test (ad_97 vs ad_174) to the 'first-order cue' research question. |
| `case_632` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_634` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_635` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_638` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_639` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_640` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_641` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_642` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
| `case_643` | **PASS** | PASS | skipped | All SQLite/cap/as_of/citation checks passed. |
