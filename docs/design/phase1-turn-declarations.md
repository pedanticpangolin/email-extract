# Phase 1 turn declarations (Turn 1.0a specification)

Every Phase 1 turn declares, **before it runs**, the modules it will create or change and the **new test
function names** it will add, and a collection test asserts the declaration
(`docs/design/phase1-ledgers.md`, section (e)). This document holds those declarations. The format is the
machine-readable one: one fenced block per turn, `module:` / `test:` / `stop:` lines, plus an allow-list
block (section (d)).

**Turns 1.0b, 1.0c and 1.0d are exact** -- they run immediately after this document and their prompts
will not change what is declared here. **Turns 1.1 to 1.10 are a first declaration**: each turn's own
prompt **may refine** the list (split a module, rename a test) as long as the refinement is declared in
that prompt and the collection test still passes. The refinement is expected for 1.6/1.7 (the quote
turns), where the owner's catalogue review can move a rule between the text and DOM families.

Every turn below is **owner-committed before the next** ("owner commit: yes"); Turn 1.0c is committed
**per family** (three commits). No turn commits itself.

## Turn 1.0b -- contract plus oracle declarations

```declaration turn=1.0b
module: emailextract/ids.py
module: emailextract/versions.py
module: emailextract/model.py
module: emailextract/evals/l1.py
module: emailextract/evals/labels.py
module: tools/runboth.py
module: tools/update_label_ledger.py
module: tests/ledger/label_ledger.json
module: tests/ledger/facts_ledger.json
test: tests/test_contract_axes.py::test_axis_field_requires_its_value_field
test: tests/test_contract_axes.py::test_phase1_status_is_none_iff_the_axis_is_not_built
test: tests/test_contract_axes.py::test_built_status_carries_the_built_axis_marker
test: tests/test_contract_axes.py::test_an_impossible_axis_pair_raises
test: tests/test_contract_axes.py::test_not_built_in_phase1_is_registered_and_the_axis_ids_are_closed
test: tests/test_type_verdicts.py::test_each_verdict_is_a_tri_value
test: tests/test_type_verdicts.py::test_unrecognized_is_a_value_not_unknown
test: tests/test_type_verdicts.py::test_disagreement_needs_two_families
test: tests/test_type_verdicts.py::test_unknown_iff_no_family_and_magic_wins
test: tests/test_contract_phase1.py::test_quote_boundary_and_view_level_records_freeze
test: tests/test_contract_phase1.py::test_run_record_carries_every_cap_and_the_two_new_reasons
test: tests/test_contract_msg.py::test_output_schema_version_is_six
test: tests/test_label_ledger.py::test_every_covered_path_is_recorded
test: tests/test_label_ledger.py::test_a_changed_label_is_refused
test: tests/test_label_ledger.py::test_a_removed_label_is_refused
test: tests/test_label_ledger.py::test_an_unrecorded_label_is_refused
test: tests/test_facts_ledger.py::test_the_phase1_fact_ids_match_the_ledger
test: tests/test_facts_ledger.py::test_a_moved_fact_phase_fails_the_ledger
test: tests/test_facts_ledger.py::test_the_deferred_set_is_closed_and_empty
test: tests/test_label_leak.py::test_no_package_file_names_a_fixture_path_or_filename
test: tests/test_turn_declarations.py::test_every_declared_test_is_collected
test: tests/test_turn_declarations.py::test_every_undeclared_test_fails_the_declaration
test: tests/test_benign_flag.py::test_the_benign_reason_ids_are_closed
test: tests/test_benign_flag.py::test_an_unknown_benign_reason_is_a_label_error
test: tests/test_runboth.py::test_runboth_runs_under_both_interpreters_and_reports_the_pair
stop: after the contract and the FACTS declarations are frozen (before any fixtures turn)
```

Allow-list (`turn=1.0b`): `emailextract/ids.py`, `emailextract/versions.py`, `emailextract/model.py`,
`emailextract/walk.py`, `emailextract/evals/l1.py`, `emailextract/evals/labels.py`, `tools/`,
`tests/ledger/`, `tests/test_contract_axes.py`, `tests/test_type_verdicts.py`,
`tests/test_contract_phase1.py`, `tests/test_label_ledger.py`, `tests/test_facts_ledger.py`,
`tests/test_label_leak.py`, `tests/test_turn_declarations.py`, `tests/test_benign_flag.py`,
`tests/test_runboth.py`, `docs/design/phase1-turn-declarations.md`. **Not** `fixtures/**` or
`*.expected.json` (1.0b writes no label).

**Turn 1.0b measures nothing** (its results are declarations and the two ledgers); there is no empirical
result to record.

## Turn 1.0c -- fixtures and hand-typed sidecars, by family

**Three commits, one per family** (`docs/design/phase1-fixtures.md`); each family is at most 30 pairs and
its tests are the family's loader check. The declaration is **split into three blocks -- 1.0c-A, 1.0c-B and
1.0c-C -- so a commit that lands one family can be checked on its own**; the **owner commit point is per
family**. The two later blocks carry a `pending:` line until their family lands: the declaration test
(`tests/test_turn_declarations.py`) honours it by not requiring a pending turn's declared tests to be
collected (they do not exist yet) and by not requiring its declared modules to exist. The `pending:` line is
removed by the commit that lands that family, which also adds the family's structure tests to its block.

```declaration turn=1.0c-A
module: tools/make_fixtures.py
module: tools/write_raw_fixtures.py
module: fixtures/generated/
module: fixtures/raw/
module: tests/ledger/label_ledger.json
test: tests/test_fixture_census.py::test_every_design_phase1_fixture_is_in_the_catalogue
test: tests/test_fixture_census.py::test_every_catalogue_row_has_a_committed_fixture
test: tests/test_phase1_family_a.py::test_the_headers_family_labels_load_and_are_ledgered
test: tests/test_phase1_family_a.py::test_every_family_a_fact_id_is_declared
test: tests/test_phase1_family_a.py::test_every_typed_span_slices_the_fixture_bytes
test: tests/test_phase1_family_a.py::test_every_family_a_gap_id_is_a_known_id
test: tests/test_phase1_family_a.py::test_the_family_meets_the_facts_the_catalogue_names
test: tests/test_phase1_family_a.py::test_the_new_fact_shapes_are_well_formed
test: tests/test_phase1_family_a.py::test_the_span_check_fails_on_a_planted_wrong_span
test: tests/test_phase1_family_a.py::test_the_coverage_check_fails_on_a_missing_fact
stop: after the headers, date and address family (commit 1 of 3)
```

Allow-list (`turn=1.0c-A`): `fixtures/generated/`, `fixtures/raw/` (`SHA256SUMS` appended only),
`tools/make_fixtures.py`, `tools/write_raw_fixtures.py`, `tests/ledger/label_ledger.json`,
`tests/test_fixture_census.py`, `tests/test_phase1_family_a.py`, `docs/design/phase1-turn-declarations.md`.
The `fixtures/**` and `*.expected.json` paths are **only** allowed in the three 1.0c commits and in no later
turn.

```declaration turn=1.0c-B
module: tools/make_fixtures.py
module: tools/write_raw_fixtures.py
module: fixtures/generated/
module: fixtures/raw/
module: tests/ledger/label_ledger.json
test: tests/test_phase1_family_b.py::test_the_body_family_labels_load_and_are_ledgered
test: tests/test_phase1_family_b.py::test_every_family_b_fact_id_is_declared
test: tests/test_phase1_family_b.py::test_every_typed_span_slices_the_fixture_bytes
test: tests/test_phase1_family_b.py::test_every_family_b_gap_id_is_a_known_id
test: tests/test_phase1_family_b.py::test_the_family_meets_the_facts_the_catalogue_names
test: tests/test_phase1_family_b.py::test_the_new_fact_shapes_are_well_formed
test: tests/test_phase1_family_b.py::test_the_span_check_fails_on_a_planted_wrong_span
test: tests/test_phase1_family_b.py::test_the_coverage_check_fails_on_a_missing_fact
stop: after the body and HTML family (commit 2 of 3)
```

Allow-list (`turn=1.0c-B`): `fixtures/generated/`, `fixtures/raw/` (`SHA256SUMS` appended only),
`tools/make_fixtures.py`, `tools/write_raw_fixtures.py`, `tests/ledger/label_ledger.json`,
`tests/test_fixture_census.py`, `tests/test_phase1_family_b.py`, `docs/design/phase1-turn-declarations.md`.

```declaration turn=1.0c-C
module: tools/make_fixtures.py
module: tools/write_raw_fixtures.py
module: fixtures/generated/
module: fixtures/raw/
module: tests/ledger/label_ledger.json
module: tests/ledger/corpus.json
module: tests/ledger/behavior_ledger.json
module: tests/test_phase1_family_c.py
module: tests/test_fixture_census.py
module: docs/design/phase1-turn-declarations.md
test: tests/test_phase1_family_c.py::test_the_attachments_family_labels_load_and_are_ledgered
test: tests/test_phase1_family_c.py::test_every_family_c_fact_id_is_declared
test: tests/test_phase1_family_c.py::test_every_typed_span_slices_the_fixture_bytes
test: tests/test_phase1_family_c.py::test_every_family_c_gap_id_is_a_known_id
test: tests/test_phase1_family_c.py::test_the_family_meets_the_facts_the_catalogue_names
test: tests/test_phase1_family_c.py::test_the_new_fact_shapes_are_well_formed
test: tests/test_phase1_family_c.py::test_the_span_check_fails_on_a_planted_wrong_span
test: tests/test_phase1_family_c.py::test_the_coverage_check_fails_on_a_missing_fact
test: tests/test_phase1_family_c.py::test_every_zip_payload_is_stored_and_no_png_is_compressed
test: tests/test_phase1_family_c.py::test_every_fixture_is_under_64_kb
stop: after the attachments/caps family (the last of the three), before Turn 1.0d
```

Allow-list (`turn=1.0c-C`): `fixtures/generated/`, `fixtures/raw/` (`SHA256SUMS` appended only),
`tools/make_fixtures.py`, `tools/write_raw_fixtures.py`, `tests/ledger/label_ledger.json`,
`tests/test_fixture_census.py`, `tests/test_phase1_family_c.py`, `docs/design/phase1-turn-declarations.md`.

## Turn 1.0d -- entry point, limits, named errors, the HTML decision experiment

```declaration turn=1.0d
module: emailextract/parse.py
module: emailextract/versions.py
module: tools/html_experiment.py
module: docs/design/html-parser-experiment.md
module: docs/design/phase1-empirical.md
test: tests/test_parse_entry.py::test_parse_requires_limits_with_no_default
test: tests/test_parse_entry.py::test_limits_untrusted_constructor_supplies_the_caps
test: tests/test_parse_entry.py::test_parse_sniffs_cfb_msg_as_a_named_error
test: tests/test_parse_entry.py::test_parse_sniffs_rfc822_after_an_optional_bom
test: tests/test_parse_entry.py::test_parse_returns_a_named_error_on_garbage
test: tests/test_parse_entry.py::test_parse_container_kind_overrides_the_sniff
test: tests/test_parse_entry.py::test_parse_carries_invalid_input_for_a_non_bytes_input
test: tests/test_parse_entry.py::test_parse_returns_input_over_cap_before_any_sniff
test: tests/test_parse_entry.py::test_parse_returns_invalid_container_kind
test: tests/test_parse_entry.py::test_every_invalid_limits_field_raises_the_named_error
test: tests/test_parse_entry.py::test_limits_construction_is_the_only_named_error_raised
test: tests/test_parse_entry.py::test_parse_never_raises_on_hostile_bytes
test: tests/test_parse_entry.py::test_parse_module_does_not_import_the_stdlib_email_module
test: tests/test_html_parser_experiment.py::test_the_experiment_runs_over_every_html_fixture
test: tests/test_html_parser_experiment.py::test_the_experiment_records_the_libxml2_version_and_error_log
test: tests/test_html_parser_experiment.py::test_the_chosen_candidate_places_quote_containers_identically
test: tests/test_html_parser_experiment.py::test_an_unclosed_blockquote_is_recorded_not_closed
test: tests/test_html_parser_experiment.py::test_the_experiment_document_names_the_pinned_wheel
test: tests/test_html_parser_experiment.py::test_htmltext_version_gates_the_projection
test: tests/test_html_parser_experiment.py::test_the_package_imports_with_lxml_blocked
stop: after the HTML decision document and the entry point's named errors
```

Allow-list (`turn=1.0d`): `emailextract/parse.py`, `emailextract/versions.py`,
`docs/design/html-parser-experiment.md`, `docs/design/phase1-empirical.md`,
`tests/test_parse_entry.py`, `tests/test_html_parser_experiment.py`,
`docs/design/phase1-turn-declarations.md`. Not `fixtures/**`.

## Turn 1.1 -- `headers.py`, `rfc2047.py`, the walker tolerance, the header scanner

```declaration turn=1.1
module: emailextract/headers.py
module: emailextract/rfc2047.py
module: emailextract/walk.py
module: emailextract/versions.py
module: tests/support/stdlib_scanner.py
test: tests/test_headers.py::test_field_paragraphs_keep_order_and_duplicates
test: tests/test_headers.py::test_an_obs_fold_is_one_field
test: tests/test_headers.py::test_each_field_carries_its_raw_byte_span
test: tests/test_headers.py::test_the_header_region_ends_at_the_first_empty_line
test: tests/test_headers.py::test_a_malformed_line_fails_open
test: tests/test_headers.py::test_leading_bom_is_a_prelude_and_the_first_field_is_read
test: tests/test_headers.py::test_mbox_from_line_is_a_prelude_and_the_first_field_is_read
test: tests/test_headers.py::test_a_duplicate_header_records_the_gap
test: tests/test_headers.py::test_eight_bit_header_bytes_render_verbatim
test: tests/test_headers.py::test_mixed_case_names_are_lowercased_for_lookup_not_for_display
test: tests/test_rfc2047.py::test_a_valid_word_decodes
test: tests/test_rfc2047.py::test_an_invalid_word_records_the_gap
test: tests/test_rfc2047.py::test_whitespace_between_encoded_words_is_dropped
test: tests/test_rfc2047.py::test_a_split_character_joins_only_for_the_same_charset
test: tests/test_rfc2047.py::test_a_split_character_joins_across_spellings_of_one_charset
test: tests/test_rfc2047.py::test_an_rfc2231_language_suffix_on_the_charset_is_accepted
test: tests/test_rfc2047.py::test_unfold_keeps_the_whitespace
test: tests/test_rfc2231.py::test_continuations_reassemble_by_index
test: tests/test_rfc2231.py::test_a_missing_or_duplicate_index_is_an_error
test: tests/test_rfc2231.py::test_a_charset_on_segment_zero_only_is_legal
test: tests/test_rfc2231.py::test_a_star_name_shadows_the_plain_name
test: tests/test_rfc2231.py::test_an_encoded_word_in_a_parameter_is_a_recorded_fallback
test: tests/test_headers.py::test_the_lone_cr_gap_is_recorded_in_the_header_region
test: tests/test_headers.py::test_the_walker_tolerance_bumps_the_parser_version
test: tests/test_stdlib_header_scanner.py::test_field_names_and_order_match_the_stdlib_raw_view
test: tests/test_stdlib_header_scanner.py::test_the_scanner_disagrees_only_where_the_stdlib_shares_the_misreading
test: tests/test_headers.py::test_gap_falsification_duplicate_header_and_leading_bom
test: tests/test_headers.py::test_a_seeded_fuzz_of_the_header_stage_never_raises
test: tests/test_rfc2047.py::test_a_seeded_fuzz_of_the_word_decoder_never_raises
test: tests/test_rfc2231.py::test_a_seeded_fuzz_of_the_parameter_parser_never_raises
stop: after headers, folds and raw spans; rfc2047.py becomes its own turn if it grows past its ceiling
```

Allow-list (`turn=1.1`): `emailextract/headers.py`, `emailextract/rfc2047.py`, `emailextract/walk.py`,
`emailextract/versions.py`, `tests/support/stdlib_scanner.py`, `tests/test_headers.py`,
`tests/test_rfc2047.py`, `tests/test_rfc2231.py`, `tests/test_stdlib_header_scanner.py`,
`tests/ledger/label_ledger.json`, `docs/design/phase1-empirical.md`,
`docs/design/phase1-turn-declarations.md`. **Not** `fixtures/**` or `*.expected.json`.

## Turn 1.2 -- `addresses.py`

```declaration turn=1.2
module: emailextract/addresses.py
test: tests/test_addresses.py::test_an_addr_spec_gets_one_span
test: tests/test_addresses.py::test_a_quoted_display_name_with_a_comma_is_one_address
test: tests/test_addresses.py::test_a_group_preserves_its_members
test: tests/test_addresses.py::test_a_zero_member_group_is_empty_not_absent
test: tests/test_addresses.py::test_an_unparseable_address_is_unknown_with_its_raw_value
test: tests/test_addresses.py::test_an_idn_domain_is_kept_verbatim
test: tests/test_addresses.py::test_an_smtputf8_local_part_is_kept_verbatim
test: tests/test_addresses.py::test_obs_route_is_recorded
test: tests/test_addresses.py::test_cfws_does_not_split_an_address
test: tests/test_addresses.py::test_a_trailing_comma_is_tolerated
test: tests/test_addresses.py::test_the_own_tokenizer_returns_a_reason_where_parseaddr_loses_the_span
test: tests/test_addresses.py::test_the_advisory_stdlib_diff_is_printed_never_gated
test: tests/test_addresses.py::test_the_address_row_maps_onto_the_facts_row_shape
test: tests/test_addresses.py::test_an_unbalanced_quote_or_angle_bracket_is_unparsed
test: tests/test_addresses.py::test_a_mutation_flips_the_gate_for_every_address_state
test: tests/test_addresses.py::test_the_group_with_a_mutation_dropping_a_member_fails_the_gate
test: tests/test_addresses.py::test_every_emitted_gap_id_has_a_mutation_case
test: tests/test_addresses.py::test_a_seeded_fuzz_of_the_tokenizer_never_raises
test: tests/test_addresses.py::test_the_tokenizer_is_linear_in_the_input
test: tests/test_addresses.py::test_the_address_facts_are_live_over_the_corpus
stop: after the address tokenizer and its advisory comparator (the disagreements are recorded, not gated)
```

Allow-list (`turn=1.2`): `emailextract/addresses.py` (new), `emailextract/headers.py` (only the
narrow wiring that calls `addresses.py` for the `address_list` kinds), `emailextract/evals/l1.py`
(the two measurers), `tests/test_addresses.py`, `tests/support/stdlib_scanner.py` (the advisory
address diff, never imported by the package), `tests/ledger/label_ledger.json` (only the hashes of
the oracle files changed), `tests/ledger/behavior_ledger.json` (appended lines only),
`tests/test_turn_declarations.py` and `tests/test_l1_gate.py` and `tests/test_phase0_scope.py`
(narrow edits the turn's changes force), `docs/design/phase1-empirical.md`,
`docs/design/phase1-turn-declarations.md`. Not `fixtures/**` or `*.expected.json`.

## Turn 1.3 -- `dates.py`

```declaration turn=1.3
module: emailextract/dates.py
module: emailextract/headers.py
module: emailextract/evals/l1.py
module: tests/support/stdlib_scanner.py
module: tests/ledger/label_ledger.json
test: tests/test_dates.py::test_a_stated_zone_is_recorded_with_its_offset
test: tests/test_dates.py::test_minus_zero_is_not_plus_zero
test: tests/test_dates.py::test_an_absent_zone_is_zone_absent
test: tests/test_dates.py::test_an_optional_day_name_is_accepted
test: tests/test_dates.py::test_the_obs_zone_table_is_applied
test: tests/test_dates.py::test_an_offset_out_of_range_is_recorded_not_repaired
test: tests/test_dates.py::test_an_invalid_date_returns_a_reason_never_an_epoch
test: tests/test_dates.py::test_the_parser_never_raises_on_input_content
test: tests/test_dates.py::test_a_reason_id_where_parsedate_to_datetime_raises
test: tests/test_dates.py::test_the_stdlib_date_diff_is_recorded_only
test: tests/test_dates.py::test_the_rfc5322_examples_and_obs_forms_parse
test: tests/test_dates.py::test_a_leap_second_is_recorded_not_silently_rolled
test: tests/test_dates.py::test_cfws_and_comments_do_not_split_or_supply_the_zone
test: tests/test_dates.py::test_the_calendar_table_matches_hand_checked_dates
test: tests/test_dates.py::test_the_date_row_maps_onto_the_facts_row_shape
test: tests/test_dates.py::test_a_mutation_flips_the_gate_for_every_date_fact
test: tests/test_dates.py::test_every_emitted_date_gap_id_has_a_mutation_case
test: tests/test_dates.py::test_a_seeded_fuzz_of_the_parser_never_raises
test: tests/test_dates.py::test_the_parser_is_linear_in_the_input
test: tests/test_dates.py::test_the_date_facts_are_live_over_the_corpus
stop: after the date parser and its advisory comparator
```

**Refinement declared by the Turn 1.3 prompt (allowed: "add any extra to the block, which is
allowed, and say so").** The frozen block named one module and ten tests. The turn adds the
four modules the oracle wiring needs -- `emailextract/headers.py` (the narrow wiring that calls
`dates.py` for the `date_time` kinds and the Date-absent case), `emailextract/evals/l1.py` (the
two measurers), `tests/support/stdlib_scanner.py` (the advisory date diff) and
`tests/ledger/label_ledger.json` (the oracle hashes) -- plus the ten extra test names above
(RFC examples and obs-forms, the leap second, CFWS/comments, the calendar table, the fact row
shape, the per-fact mutation, the per-gap anti-vacuity triple, the fuzz, linearity, and the
live-fact sweep). Twenty tests, under the turn's ceiling of 25.

Allow-list (`turn=1.3`): `emailextract/dates.py`, `emailextract/headers.py`,
`emailextract/evals/l1.py`, `tests/support/stdlib_scanner.py`, `tests/ledger/label_ledger.json`,
`tests/ledger/behavior_ledger.json`, `tests/test_dates.py`, `docs/design/phase1-empirical.md`,
`docs/design/phase1-turn-declarations.md`, and the narrow forced edits to the existing tests
named in the turn report (`tests/test_turn_declarations.py`, `tests/test_l1_gate.py`,
`tests/test_addresses.py`, `tests/test_phase0_scope.py`). Not `fixtures/**` or `*.expected.json`.

## Turn 1.4 -- `text.py`: per-part text, alias table, offset maps, the one line model

```declaration turn=1.4
module: emailextract/text.py
module: emailextract/versions.py
test: tests/test_text.py::test_a_strict_identity_decode_builds_an_exact_offset_map
test: tests/test_text.py::test_spans_partition_the_raw_bytes_and_the_text
test: tests/test_text.py::test_a_fresh_redecode_of_a_slice_equals_the_text_slice
test: tests/test_text.py::test_a_strict_decode_round_trips_by_encoding_back
test: tests/test_text.py::test_a_joined_slice_rebuilds_the_raw_bytes
test: tests/test_text.py::test_an_anti_vacuity_mutant_on_a_span_length_fails
test: tests/test_text.py::test_a_bom_stays_exact_for_plain_utf8
test: tests/test_text.py::test_a_qp_or_base64_part_is_part_level_with_a_reason
test: tests/test_text.py::test_a_stateful_charset_is_multibyte_without_offset_map
test: tests/test_text.py::test_a_part_level_row_emits_no_within_part_byte_span
test: tests/test_text.py::test_the_used_charset_not_the_declared_one_keys_the_map
test: tests/test_text.py::test_the_coordinate_space_does_not_normalise_crlf
test: tests/test_text.py::test_the_charset_ladder_only_runs_over_text_parts
test: tests/test_text.py::test_the_splitter_line_starts_equal_iter_lines_over_a_cr_body
test: tests/test_text.py::test_flowed_space_unstuffing_runs_before_gt_counting
test: tests/test_text.py::test_flowed_soft_break_join_is_the_recorded_gap
test: tests/test_text.py::test_the_splitter_does_not_break_on_form_feed_or_u2028
test: tests/test_text.py::test_no_second_line_splitter_in_text_py
test: tests/test_text.py::test_the_text_part_decision_is_not_widened
test: tests/test_text.py::test_the_alias_table_is_closed_sorted_and_collision_free
test: tests/test_text.py::test_an_unknown_charset_name_is_unknown_not_an_exception
test: tests/test_text.py::test_an_alias_never_widens_a_charset
test: tests/test_text.py::test_the_alias_table_is_the_single_charset_resolution_point
test: tests/test_text.py::test_every_emitted_gap_id_has_an_anti_vacuity_case
test: tests/test_text.py::test_every_gap_emitted_over_the_corpus_is_catalogued
test: tests/test_text.py::test_the_flowed_declaration_is_read_case_insensitively
test: tests/test_text.py::test_text_properties_hold_over_a_seeded_fuzz
test: tests/test_text.py::test_a_planted_raiser_makes_the_fuzz_fail
test: tests/test_text.py::test_the_decode_and_the_map_are_linear_on_a_megabyte_body
test: tests/test_text.py::test_the_committed_body_text_labels_are_green_on_a_copy
test: tests/test_text.py::test_a_wrong_body_text_fails_the_gate
test: tests/test_text.py::test_a_wrong_body_text_precision_fails_the_gate
test: tests/test_text.py::test_a_wrong_body_text_reason_fails_the_gate
test: tests/test_text.py::test_a_missing_body_text_row_fails_the_gate
test: tests/test_text.py::test_the_stdlib_scanner_agrees_on_benign_leaf_text
test: tests/test_text.py::test_the_stdlib_text_exclusions_are_closed_and_reachable
stop: after the offset map and the shared line model, before the alias table's full sweep
```

The block above is Turn 1.4 as executed. The last twenty `test:` lines are the **extras the
turn's own prompt allowed** ("add any extra to the block, which is allowed, and say so"): the
source test that forbids a second line splitter, the form-feed/U+2028 anti-`splitlines` test,
the no-widening tests for the text-part decision and the alias table, the alias-table closure
and single-resolution-point tests, the gap catalogue with its anti-vacuity case, the seeded
fuzz with its planted raiser, the 1 MB linearity test and the five L1 falsifiability tests for
`body.text`. They are declared here and collected.

Allow-list (`turn=1.4`): `emailextract/text.py`, `emailextract/walk.py`, `emailextract/versions.py`,
`emailextract/rfc2047.py`, `emailextract/evals/l1.py`, `tests/test_text.py`,
`tests/support/stdlib_scanner.py`, `tests/ledger/label_ledger.json`, `tests/ledger/behavior_ledger.json`,
`docs/design/phase1-empirical.md`, `docs/design/phase1-turn-declarations.md`, and the narrow forced
edits the turn reports (`tests/test_phase0_scope.py`, `tests/test_turn_declarations.py`,
`tests/test_versions.py`, `tests/test_l1_gate.py`). Not `fixtures/**` or `*.expected.json`.

## Turn 1.5 -- selection, `htmltree.py`, `htmltext.py`

```declaration turn=1.5
module: emailextract/htmltree.py
module: emailextract/htmltext.py
module: emailextract/selection.py
module: emailextract/versions.py
test: tests/test_htmltree.py::test_the_tree_records_a_projected_span_per_element
test: tests/test_htmltree.py::test_the_tree_records_the_referenced_cid_set
test: tests/test_htmltree.py::test_an_unclosed_container_is_recorded_not_closed
test: tests/test_htmltree.py::test_style_and_script_are_dropped_from_the_projection
test: tests/test_htmltree.py::test_the_tree_is_bounded_and_a_cap_hit_is_a_recorded_state
test: tests/test_htmltree.py::test_a_stray_end_tag_a_mis_nesting_and_a_duplicate_attribute_are_recorded
test: tests/test_htmltree.py::test_the_implied_end_table_closes_the_open_element
test: tests/test_htmltree.py::test_the_tree_never_raises_over_a_seeded_mutation_set
test: tests/test_htmltext.py::test_the_projection_is_stamped_with_htmltext_version
test: tests/test_htmltext.py::test_an_img_and_an_href_projection_match_the_tree_spans
test: tests/test_htmltext.py::test_the_projection_rule_id_is_the_htmltext_versions_projection_input
test: tests/test_htmltext.py::test_the_node_to_span_map_nests_and_siblings_are_ordered
test: tests/test_htmltext.py::test_the_committed_html_spans_labels_agree_with_the_bytes_row_for_row
test: tests/test_htmltext.py::test_the_projection_never_touches_the_network_or_the_filesystem
test: tests/test_htmltext.py::test_a_remote_or_data_uri_alt_is_not_projected
test: tests/test_htmltext.py::test_a_project_cap_is_a_recorded_state_not_an_exception
test: tests/test_htmltext.py::test_odd_inputs_project_without_raising
test: tests/test_selection.py::test_the_display_rule_selects_the_plain_alternative
test: tests/test_selection.py::test_a_selected_html_alternative_marks_the_plain_unselected
test: tests/test_selection.py::test_an_alternative_group_id_is_message_local
test: tests/test_selection.py::test_a_plain_effectively_empty_alternative_is_the_fact
test: tests/test_selection.py::test_a_digest_child_without_content_type_is_the_gap
test: tests/test_selection.py::test_a_text_calendar_alternative_is_a_view_not_an_attachment
test: tests/test_selection.py::test_the_cid_helper_is_deterministic_for_sets
test: tests/test_selection.py::test_a_message_with_no_text_part_selects_none_and_records_the_gap
test: tests/test_selection.py::test_the_cid_reference_set_comes_from_the_tree_and_is_deduplicated_in_order
test: tests/test_selection.py::test_a_cid_a_remote_url_and_a_data_uri_are_three_distinct_kinds
test: tests/test_selection.py::test_the_cid_helper_is_set_arithmetic_and_case_sensitive
test: tests/test_selection.py::test_the_selection_path_touches_no_socket_and_no_open
test: tests/test_selection.py::test_every_emitted_gap_id_has_an_anti_vacuity_case
test: tests/test_selection.py::test_every_gap_emitted_over_the_corpus_is_catalogued
test: tests/test_selection.py::test_the_stdlib_scanner_agrees_on_html_shape
test: tests/test_selection.py::test_the_stdlib_html_exclusions_are_closed_and_reachable
test: tests/test_selection.py::test_the_html_shape_comparison_can_fail
test: tests/test_selection.py::test_the_html_and_selection_stages_never_raise_over_a_seeded_fuzz
test: tests/test_selection.py::test_a_planted_raiser_makes_the_html_fuzz_fail
test: tests/test_selection.py::test_the_html_stages_are_linear_on_a_megabyte_body
test: tests/test_selection.py::test_the_corpus_projection_hash_is_interpreter_stable
test: tests/test_selection.py::test_an_untampered_html_copy_is_green
test: tests/test_selection.py::test_a_wrong_sidecar_for_each_new_body_fact_fails_the_gate
test: tests/test_htmltree.py::test_the_cid_reference_set_feeds_cid_dangling_and_unreferenced
stop: after htmltree.py and the node-to-span map, before selection and the cid set
```

**Turn 1.5 as executed, in two halves.** Turn 1.5a landed ``htmltree.py`` and ``htmltext.py``
(the element tree, the projection, the node-to-span map) and stopped at the block's ``stop:``
line; Turn 1.5b landed ``selection.py`` (the referenced-cid set, the alternative grouping, the
display rule, the D16 emptiness fact) and the Phase 1 gap channel beside it, plus the oracle
rows and the five new facts' gate proofs. The extras declared in the block -- the four extra
``tests/test_htmltree.py`` cases, the six extra ``tests/test_htmltext.py`` cases (Turn 1.5a)
and the sixteen ``tests/test_selection.py`` extras (the fact's neighbours, the cid helpers, the
gap catalogue with its anti-vacuity triple, the stdlib HTML shape comparison with its closed
exclusions, the seeded fuzz with its planted raiser, the 1 MB linearity test, the
interpreter-stability hash and the L1 falsifiability proofs for the five new facts) -- are the
extras both halves' prompts allowed ("add any extra to the block, which is allowed, and say
so"). They are declared here and collected, so the turn is appended to ``BUILT_TURNS``.

**Turn 1.5a as executed.** The four extra `tests/test_htmltree.py` cases (the cap state, the
stray/mis-nesting/duplicate records, the implied-end table, the seeded mutation sweep) and
the six extra `tests/test_htmltext.py` cases (the rule-id key, the nesting/ordering map,
the label-agreement sweep with its pinned findings, the no-network/no-file guard, the
remote/`data:` projection, the cap state and the odd-input sweep) are the **extras the
half's own prompt allowed** ("add any extra to the block, which is allowed, and say so").
Turn 1.5a stopped at its pre-declared stop point (after ``htmltree.py`` and the node-to-span
map), so the ``selection.py`` cases and
``test_the_cid_reference_set_feeds_cid_dangling_and_unreferenced`` were **declared but not
collected** at that commit.

Allow-list (`turn=1.5`): `emailextract/htmltree.py`, `emailextract/htmltext.py`,
`emailextract/selection.py`, `emailextract/versions.py`, `tests/test_htmltree.py`,
`tests/test_htmltext.py`, `tests/test_selection.py`, `tests/support/stdlib_scanner.py`,
`tests/support/html_projection_hash.py`, `tests/ledger/label_ledger.json`,
`tests/ledger/behavior_ledger.json`, `docs/design/phase1-empirical.md`,
`docs/design/phase1-turn-declarations.md`, and the narrow forced edits the turn reports
(`tests/test_phase0_scope.py`, `tests/test_html_parser_experiment.py`,
`tests/test_turn_declarations.py`, `tests/test_l1_gate.py`). Not `fixtures/**`.

## The quote catalogue increment (between 1.5 and 1.6)

```declaration turn=quote-catalogue
module: fixtures/generated/
module: fixtures/raw/
module: docs/design/quote-catalogue-review.md
test: tests/test_quote_catalogue.py::test_every_catalogue_row_is_reviewable
test: tests/test_quote_catalogue.py::test_the_catalogue_labels_load_and_are_ledgered
test: tests/test_quote_catalogue.py::test_the_not_v1_rows_are_absent_from_the_rules
test: tests/test_quote_catalogue.py::test_the_reviewability_check_fails_on_a_missing_quotation
test: tests/test_quote_catalogue.py::test_the_quote_span_check_fails_on_a_planted_wrong_span
test: tests/test_quote_catalogue.py::test_every_quote_html_span_is_rederived_by_an_independent_projection
test: tests/test_quote_catalogue.py::test_the_html_projection_check_fails_on_a_planted_wrong_span
test: tests/test_quote_catalogue.py::test_the_quote_catalogue_fixtures_regenerate_byte_identically
test: tests/test_quote_catalogue.py::test_the_three_hole_rows_exist_and_type_the_decided_rules
stop: after the owner's row-by-row review (delegated 2026-10-05) and the three hole rows (27-29), before any quote rule is written
```

Allow-list (`turn=quote-catalogue`): `fixtures/generated/`, `tests/ledger/label_ledger.json`,
`tests/test_quote_catalogue.py`, `docs/design/quote-catalogue-review.md`,
`docs/design/phase1-turn-declarations.md`. **Owner review is a hard gate**: the increment does not
proceed to 1.6 until the owner has reviewed the rows (decision 13).

## Turn 1.5c -- limits enforcement (the new declared turn)

```declaration turn=1.5c
module: emailextract/walk.py
module: emailextract/parse.py
module: emailextract/evals/l1.py
module: emailextract/evals/falsify.py
module: tests/test_limits.py
module: tests/test_parse_entry.py
module: tests/test_behavior_ledger.py
module: tests/test_turn_declarations.py
module: docs/design/phase1-empirical.md
module: docs/design/phase1-build-spec.md
module: tests/ledger/label_ledger.json
test: tests/test_limits.py::test_the_cap_reasons_are_exactly_the_models_closed_skipped_reasons
test: tests/test_limits.py::test_a_cap_hit_is_the_existing_status_reason_and_a_cap_record
test: tests/test_limits.py::test_the_depth_cap_boundary_is_at_one_below_and_one_above
test: tests/test_limits.py::test_the_part_count_cap_boundary_is_at_one_below_and_one_above
test: tests/test_limits.py::test_the_header_bytes_cap_boundary_is_at_one_below_and_one_above
test: tests/test_limits.py::test_the_decoded_part_cap_boundary_is_at_one_below_and_one_above
test: tests/test_limits.py::test_the_decoded_total_cap_boundary_is_at_one_below_and_one_above
test: tests/test_limits.py::test_a_part_over_the_decoded_cap_is_skipped_and_its_sha256_is_unknown
test: tests/test_limits.py::test_every_later_part_is_skipped_once_the_total_cap_is_reached
test: tests/test_limits.py::test_a_quoted_printable_escape_bomb_is_bounded_and_skipped
test: tests/test_limits.py::test_cap_deep_nesting_records_the_depth_cap_and_nothing_under_untrusted
test: tests/test_limits.py::test_cap_large_part_count_records_the_part_count_cap_and_nothing_under_untrusted
test: tests/test_limits.py::test_cap_enormous_header_block_records_the_header_bytes_cap_and_nothing_under_untrusted
test: tests/test_limits.py::test_cap_very_long_base64_run_records_the_size_cap_and_nothing_under_untrusted
test: tests/test_limits.py::test_cap_encoded_word_bomb_records_the_header_bytes_cap_and_nothing_under_untrusted
test: tests/test_limits.py::test_every_capped_result_accounts_for_every_byte
test: tests/test_limits.py::test_two_caps_in_one_run_are_both_recorded
test: tests/test_limits.py::test_a_capped_walk_is_deterministic_across_runs_and_interpreters
test: tests/test_limits.py::test_no_mutated_fixture_and_random_limits_raises_and_the_bytes_tile
test: tests/test_limits.py::test_the_unbounded_walk_records_no_cap_and_equals_the_untrusted_walk
test: tests/test_limits.py::test_a_boundary_storm_is_linear_under_a_cap
test: tests/test_limits.py::test_a_deep_nesting_bomb_is_bounded_by_the_depth_cap
test: tests/test_limits.py::test_the_depth_cap_off_by_one_mutant_is_caught
test: tests/test_limits.py::test_the_part_count_cap_checked_after_building_the_parts_mutant_is_caught
test: tests/test_limits.py::test_the_header_cap_checked_after_the_fields_mutant_is_caught
test: tests/test_limits.py::test_a_truncated_body_mutant_is_refused_by_the_gate
test: tests/test_limits.py::test_a_total_cap_that_does_not_accumulate_mutant_is_caught
test: tests/test_limits.py::test_a_cap_hit_that_raises_mutant_is_caught
test: tests/test_limits.py::test_a_dropped_cap_region_mutant_fails_no_silent_drop
test: tests/test_limits.py::test_a_wrong_reason_id_mutant_is_caught
test: tests/test_limits.py::test_a_cap_value_not_the_callers_mutant_is_caught
test: tests/test_limits.py::test_every_cap_reason_has_a_mutation_case
stop: after every cap is enforced and recorded and the ledgers are green, before Turn 1.8
```

**Turn 1.5c is the "limits enforcement" turn** (`email-remaining-plan-debate.md` section 1 row 1 and
section 4's limits audit): `Limits` threaded into the walker, each of the seven caps enforced as the
structure is discovered, and each hit recorded as the closed `skipped(<cap>_cap)` status plus a
`CapRecord` triple -- no new reason id, no new record, no exception. The three forced edits in existing
tests (`tests/test_parse_entry.py` and `tests/test_behavior_ledger.py`, whose `_decode_cte` stand-in
gained the `limit` keyword) and `emailextract/evals/falsify.py` (the same stand-in) are the signature
change's, and `tests/test_turn_declarations.py` gains `"1.5c"` in `BUILT_TURNS`; each is reported by the
turn, none is loosened.

Allow-list (`turn=1.5c`): `emailextract/walk.py`, `emailextract/parse.py`, `emailextract/evals/l1.py`
(one attribute read), `emailextract/evals/falsify.py` (one mutant stand-in), `tests/test_limits.py`
(new), the narrow signature-forced edits reported above, `tests/ledger/label_ledger.json` (only the two
oracle files' hashes), `docs/design/phase1-turn-declarations.md`, `docs/design/phase1-empirical.md`,
`docs/design/phase1-build-spec.md`. Not `fixtures/**`, not `*.expected.json`, not `model.py`, not
`emailextract/evals/gates.py`.

## Turn 1.6 -- quote boundaries, text family

```declaration turn=1.6
module: emailextract/quote/__init__.py
module: emailextract/quote/text_rules.py
module: emailextract/quote/i18n.py
module: emailextract/quote/resolve.py
test: tests/test_quote_text.py::test_gt_family_prefix_depth_is_per_line
test: tests/test_quote_text.py::test_on_wrote_en_fires_at_level_one
test: tests/test_quote_text.py::test_the_outlook_flat_block_needs_two_adjacent_labels
test: tests/test_quote_text.py::test_the_outlook_language_is_per_block
test: tests/test_quote_text.py::test_the_outlook_date_slot_accepts_both_tokens
test: tests/test_quote_text.py::test_a_nbsp_separator_is_accepted_after_nfc
test: tests/test_quote_text.py::test_begin_forwarded_message_is_a_forward_banner_at_level_zero
test: tests/test_quote_text.py::test_original_message_dashes_is_a_named_shape
test: tests/test_quote_text.py::test_the_dash_dash_space_signature_is_a_candidate_only
test: tests/test_quote_text.py::test_a_list_footer_underscore_run_is_detected
test: tests/test_quote_text.py::test_bottom_posting_is_legal_not_a_gap
test: tests/test_quote_text.py::test_a_non_contiguous_alternation_is_inline_reply_interleaved
test: tests/test_quote_text.py::test_an_unknown_language_label_block_is_the_i18n_gap
test: tests/test_quote_text.py::test_only_quote_boundaries_advance_the_ordinal
# Refinement (the turn's own prompt allows extras; every one is stated): the span convention,
# the one line model, the hard-wrap window's negative, the work counter, the hostile line, the
# Outlook span and the forward-banner/no-suppression case.
test: tests/test_quote_text.py::test_gt_family_span_includes_the_final_terminator_at_the_part_end
test: tests/test_quote_text.py::test_the_lone_cr_line_model_is_the_one_splitter
test: tests/test_quote_text.py::test_a_hard_wrapped_attribution_is_a_two_line_window_and_three_lines_are_not
test: tests/test_quote_text.py::test_the_scanner_is_single_pass_and_linear_in_the_line_count
test: tests/test_quote_text.py::test_the_scan_is_deterministic_on_a_hostile_single_line
test: tests/test_quote_text.py::test_an_outlook_block_span_runs_to_the_end_of_the_part
test: tests/test_quote_text.py::test_a_forward_banner_is_not_suppressed_by_an_inner_block
test: tests/test_quote_text.py::test_the_quote_rows_are_identical_on_both_interpreters
test: tests/test_quote_resolve.py::test_quote_rows_carry_per_line_depths_and_ordinals_in_document_order
test: tests/test_quote_resolve.py::test_the_view_level_is_the_higher_of_the_ordinal_and_the_deepest_depth
test: tests/test_quote_resolve.py::test_a_view_with_no_quote_boundary_and_no_prefix_line_has_no_level_row
test: tests/test_quote_resolve.py::test_the_disagreement_predicate_is_false_beside_an_all_zero_depth
test: tests/test_quote_resolve.py::test_the_label_blind_evidence_names_the_row_and_column_only
# The two renames this turn forced (their oldest names stay in the frozen Phase 0 baseline); the
# label correction that followed renamed them to assert the green corpus, Turn 1.7 renamed them
# again for the red-html state, and Turn 1.7b renamed them **back** once its adjudication made the
# html rows agree (the 1.7b note below carries the current ids):
test: tests/test_l1_gate.py::test_the_committed_corpus_is_green_with_the_quote_facts_live
test: tests/test_metrics_cli.py::test_the_cli_exits_zero_on_the_committed_corpus_with_the_quote_facts_live
stop: after the text family and the resolution rule
```

Allow-list (`turn=1.6`): `emailextract/quote/`, `emailextract/versions.py`, `emailextract/evals/l1.py`,
`tests/test_quote_text.py`, `tests/test_quote_resolve.py`, `docs/design/phase1-turn-declarations.md`,
`tests/ledger/label_ledger.json` (the oracle hash only), and the narrow test edits the turn forces
(`tests/test_turn_declarations.py` adds `1.6`; `tests/test_phase0_scope.py` adds the `quote/`
subpackage; `tests/test_versions.py` adds the new constant; `tests/test_l1_gate.py` states the
corpus the labels and the rules then agreed on). Not `fixtures/**`, not `*.expected.json`, not the
walker.

## Turn 1.6b -- the adjudicated quote conventions

```declaration turn=1.6b
module: emailextract/quote/text_rules.py
module: emailextract/quote/resolve.py
module: emailextract/versions.py
module: emailextract/evals/l1.py
module: tests/test_quote_text.py
module: tests/test_quote_resolve.py
test: tests/test_quote_text.py::test_the_line_model_has_no_phantom_trailing_line
test: tests/test_quote_text.py::test_an_attribution_span_carries_the_unprefixed_block_that_follows
test: tests/test_quote_text.py::test_a_gt_run_inside_an_attribution_is_one_boundary_with_recorded_depths
test: tests/test_quote_text.py::test_a_blank_line_after_an_attribution_leaves_the_gt_run_its_own_boundary
test: tests/test_quote_text.py::test_a_flat_block_stops_before_a_later_forward_banner
test: tests/test_quote_text.py::test_a_forward_banner_nests_a_flat_block_and_covers_every_line_to_the_end
test: tests/test_quote_text.py::test_a_span_stopping_before_a_blank_line_ends_at_the_last_content_line
test: tests/test_quote_text.py::test_every_quote_rule_id_has_a_mutation_case
test: tests/test_quote_text.py::test_a_careless_quote_mutant_is_caught
test: tests/test_quote_text.py::test_the_seeded_fuzz_over_mutated_text_parts_is_bounded
test: tests/test_quote_text.py::test_a_planted_raiser_fails_the_fuzz_with_the_seed
test: tests/test_quote_text.py::test_the_work_budget_stops_the_scan_and_the_stop_is_reported
test: tests/test_quote_resolve.py::test_the_resolution_rule_is_the_first_structural_quote_boundary
test: tests/test_quote_resolve.py::test_the_first_structural_quote_boundary_wins_over_a_later_one
test: tests/test_quote_resolve.py::test_a_forward_only_view_has_a_level_row_at_zero_with_the_banners_rule
stop: after the reviewer's adjudicated conventions (decisions 33-39), the mutation catalogue, the fuzz and the budget stop
```

Allow-list (`turn=1.6b`): `emailextract/quote/` (all), `emailextract/versions.py` (`QUOTE_RULES_VERSION`
only), `emailextract/evals/l1.py` (the measurers' evidence only), `tests/test_quote_text.py`,
`tests/test_quote_resolve.py`, `tests/ledger/label_ledger.json` (the `evals/l1.py` hash only),
`docs/design/phase1-empirical.md`, `docs/design/phase1-turn-declarations.md`,
`docs/design/phase1-build-spec.md`, and the narrow test edits the turn forces
(`tests/test_l1_gate.py` and `tests/test_metrics_cli.py` state the corpus the corrected labels give;
`tests/test_quote_catalogue.py` counts the walker's physical lines -- no phantom trailing line).
Not `fixtures/**`, not `*.expected.json`, not the walker.

### The correction that follows the label correction

The label correction landed in the sidecars and left three things: the two tests 1.6 had renamed
(their collected ids are declared in the 1.6 block above), one **html-view** label row carrying the
same phantom-line hand-typing error the correction fixed in the plain view, and the counts the
documents below still stated. `thunderbird_moz_forward_container` part 1.2's span `(9, 21)` is the
projected text `"The forwarded note.\r\n"` -- **one** physical line, per decision 33 -- so its typed
`[0, 0]` is corrected to `[0]` from the bytes, and the review document's section 20 is corrected with
it. This is an owner-visible, ledger-frozen label edit and is recorded here as the allow-list entry
the label ledger requires.

Allow-list (the correction): `docs/design/phase1-turn-declarations.md`,
`docs/design/quote-catalogue-review.md` (section 20's typed rows),
`fixtures/generated/thunderbird_moz_forward_container.expected.json` (that one row and its correction
note), `tests/ledger/label_ledger.json` (that sidecar's hash only), `docs/design/phase1-empirical.md`
and `docs/design/phase1-build-spec.md` (the counts that follow from the corrected labels).

## Turn 1.7 -- quote boundaries, DOM family and resolution

```declaration turn=1.7
module: emailextract/quote/dom_rules.py
module: emailextract/quote/resolve.py
module: emailextract/quote/__init__.py
module: emailextract/versions.py
module: emailextract/evals/l1.py
module: tests/test_quote_dom.py
module: tests/test_quote_resolve.py
module: tests/test_quote_text.py
module: tests/test_l1_gate.py
module: tests/test_metrics_cli.py
module: tests/test_attach.py
module: tests/test_turn_declarations.py
module: tests/ledger/label_ledger.json
module: docs/design/phase1-turn-declarations.md
module: docs/design/phase1-empirical.md
module: docs/design/phase1-build-spec.md
test: tests/test_quote_dom.py::test_gmail_quote_on_a_div_fires_once
test: tests/test_quote_dom.py::test_gmail_quote_on_a_blockquote_adds_no_second_ordinal
test: tests/test_quote_dom.py::test_the_attribution_wrapper_adds_no_second_ordinal
test: tests/test_quote_dom.py::test_outlook_divrplyfwd_fires
test: tests/test_quote_dom.py::test_appendonsend_and_the_x_prefix_fire
test: tests/test_quote_dom.py::test_thunderbird_moz_cite_prefix_fires
test: tests/test_quote_dom.py::test_thunderbird_moz_forward_container_is_a_forward_banner
test: tests/test_quote_dom.py::test_a_known_vendor_prefix_without_a_row_is_the_html_gap
test: tests/test_quote_dom.py::test_structural_and_prefix_ranks_resolve_per_span
test: tests/test_quote_dom.py::test_an_all_zero_depth_beside_a_structural_rule_is_normal
test: tests/test_quote_dom.py::test_the_disagreement_predicate_fires_only_when_the_ranks_differ
test: tests/test_quote_dom.py::test_the_view_level_carries_its_resolution_rule_id
# Refinement (the turn's own prompt allows extras; every one is stated): the blockquote[type=cite]
# rule, the mixed-origin nesting, the absence answer, the iterative/capped walk, the step budget, the
# mutation catalogue with its coverage test, the seeded fuzz with its planted raiser, the
# cross-interpreter DOM digest and the oracle's label-blind html evidence.
test: tests/test_quote_dom.py::test_blockquote_type_cite_is_a_boundary_and_its_value_is_case_insensitive
test: tests/test_quote_dom.py::test_an_inner_container_is_part_of_the_outer_ordinal
test: tests/test_quote_dom.py::test_the_absence_answer_is_a_bare_html_body
test: tests/test_quote_dom.py::test_the_dom_walk_is_iterative_and_survives_a_capped_tree
test: tests/test_quote_dom.py::test_the_dom_walk_step_count_is_exact_and_linear
test: tests/test_quote_dom.py::test_every_dom_rule_id_has_a_mutation_case
test: tests/test_quote_dom.py::test_a_careless_dom_mutant_is_caught
test: tests/test_quote_dom.py::test_the_seeded_fuzz_over_mutated_html_parts_is_bounded
test: tests/test_quote_dom.py::test_a_planted_raiser_fails_the_fuzz_with_the_seed
test: tests/test_quote_dom.py::test_the_dom_rows_are_identical_on_both_interpreters
test: tests/test_quote_dom.py::test_the_oracle_reports_the_html_rows_label_blind
test: tests/test_quote_dom.py::test_the_html_gaps_are_not_wired_into_the_oracle
# The two renames this turn forced: the corpus was red for exactly the html quote rows while the
# reviewer adjudicated, so Turn 1.6's green assertions were restated. Turn 1.7b renamed them back
# -- the ids below are the collected ones (the 1.6 block's lines are updated in the same edit).
test: tests/test_l1_gate.py::test_the_committed_corpus_is_green_with_the_quote_facts_live
test: tests/test_metrics_cli.py::test_the_cli_exits_zero_on_the_committed_corpus_with_the_quote_facts_live
stop: after the DOM family and the cross-family resolution
```

Allow-list (`turn=1.7`): `emailextract/quote/`, `emailextract/versions.py`, `tests/test_quote_dom.py`,
`tests/test_quote_resolve.py`, `docs/design/phase1-turn-declarations.md`. Not `fixtures/**`.

### Turn 1.7b -- the adjudication of the DOM span conventions (a note, not a new block)

Turn 1.7b is the reviewer's adjudication of 1.7's blind run (build-spec decisions 40-42, amended in
place): a DOM boundary's span is the element's projected extent exactly (no final-terminator extension),
`appendonsend` is a sentinel whose span starts at its first following element sibling, and a
`moz-cite-prefix` pulls in a following bare `blockquote` too. It adds **no test function** -- only
mutation cases (the 1.7 catalogue's `MUTANTS` grows 15 -> 18, one per amended convention) and
restatements of the five 1.7 tests in `test_quote_dom.py` that encoded the old DOM span conventions --
so it needs no new
`declaration` block. It **renames the two 1.7 tests back to the green names**, and their `test:` lines
in the 1.6 and 1.7 blocks above are updated to the current collected ids:
`tests/test_l1_gate.py::test_the_committed_corpus_is_green_with_the_quote_facts_live` and
`tests/test_metrics_cli.py::test_the_cli_exits_zero_on_the_committed_corpus_with_the_quote_facts_live`.
`QUOTE_RULES_VERSION` moves "3" -> "4"; the plain-view digest and every other version constant do not
move.

## Turn 1.8 -- `attach.py`

```declaration turn=1.8
module: emailextract/attach.py
module: emailextract/text.py
module: emailextract/selection.py
module: emailextract/evals/l1.py
module: tests/test_attach.py
module: tests/support/stdlib_scanner.py
module: tests/test_phase1_scope.py
module: tests/test_l1_gate.py
module: tests/test_turn_declarations.py
module: tests/ledger/label_ledger.json
module: docs/design/phase1-empirical.md
module: docs/design/phase1-build-spec.md
module: docs/design/phase1-turn-declarations.md
test: tests/test_attach.py::test_identity_is_the_content_sha256_not_the_path
test: tests/test_attach.py::test_an_occurrence_is_filename_message_and_part_path
test: tests/test_attach.py::test_classification_comes_from_disposition_and_filename_never_size
test: tests/test_attach.py::test_a_message_rfc822_occurrence_is_recorded_and_not_recursed
test: tests/test_attach.py::test_the_magic_table_matches_zip_ole_pdf_png_jpeg_gif_rtf_gzip_7z_rar
test: tests/test_attach.py::test_a_declared_text_plain_with_a_zip_prefix_wins_for_magic
test: tests/test_attach.py::test_magic_consulted_and_unmatched_is_the_unrecognized_value
test: tests/test_attach.py::test_a_not_computed_magic_is_unknown_with_a_reason
test: tests/test_attach.py::test_the_magic_read_is_bounded_to_the_prefix
test: tests/test_attach.py::test_container_introspection_is_not_built_in_phase1
test: tests/test_attach.py::test_type_disagreement_needs_two_families
test: tests/test_attach.py::test_type_unknown_iff_no_verdict_yields_a_family
test: tests/test_attach.py::test_the_winner_order_prefers_magic
test: tests/test_attach.py::test_the_declared_mime_verdict_keeps_the_headers_own_case
test: tests/test_attach.py::test_a_cid_reference_decides_unreferenced_and_dangling
test: tests/test_attach.py::test_a_duplicate_content_id_records_the_gap
test: tests/test_attach.py::test_a_repeated_occurrence_is_one_identity_and_two_occurrences
test: tests/test_attach.py::test_a_filename_with_an_empty_charset_is_a_recorded_fallback
test: tests/test_attach.py::test_a_nameless_message_occurrence_records_the_absent_filename_gap
test: tests/test_attach.py::test_a_decorative_hint_never_removes_an_occurrence
test: tests/test_attach.py::test_the_tracking_pixel_rule_reads_the_declared_dimensions
test: tests/test_attach.py::test_a_five_hundred_kilobyte_cap_hit_is_skipped_not_truncated
test: tests/test_attach.py::test_a_total_cap_skips_the_part_and_every_later_part
test: tests/test_attach.py::test_the_gap_ids_partition_into_emitted_and_defined
test: tests/test_attach.py::test_the_attachment_gap_ids_are_what_the_corpus_types
test: tests/test_attach.py::test_every_emitted_gap_id_has_a_mutation_case
test: tests/test_attach.py::test_a_dropped_gap_mutant_is_caught_by_the_gate
test: tests/test_attach.py::test_the_careless_mutants_are_all_named
test: tests/test_attach.py::test_a_mutant_that_takes_the_identity_from_the_filename_is_caught
test: tests/test_attach.py::test_a_mutant_that_classifies_by_size_is_caught
test: tests/test_attach.py::test_a_mutant_that_guesses_a_zip_as_docx_is_caught
test: tests/test_attach.py::test_a_mutant_that_takes_the_winner_from_declared_mime_is_caught
test: tests/test_attach.py::test_a_mutant_that_treats_unrecognized_as_a_family_is_caught
test: tests/test_attach.py::test_a_mutant_that_collapses_an_unknown_magic_is_caught
test: tests/test_attach.py::test_a_mutant_that_gives_a_zero_length_part_a_magic_value_is_caught
test: tests/test_attach.py::test_a_mutant_that_drops_a_duplicate_content_id_occurrence_is_caught
test: tests/test_attach.py::test_a_mutant_that_removes_an_occurrence_on_a_hint_is_caught
test: tests/test_attach.py::test_a_mutant_that_hints_a_referenced_image_is_caught
test: tests/test_attach.py::test_a_mutant_that_hints_a_non_one_pixel_image_is_caught
test: tests/test_attach.py::test_a_mutant_that_reads_past_the_tracking_pixel_header_is_caught
test: tests/test_attach.py::test_a_mutant_that_guesses_a_charset_for_an_empty_charset_is_caught
test: tests/test_attach.py::test_a_mutant_that_opens_a_tnef_or_zip_or_docm_attachment_is_caught
test: tests/test_attach.py::test_a_mutant_that_truncates_a_cap_hit_part_is_caught
test: tests/test_attach.py::test_a_mutant_that_invents_a_tracking_pixel_is_caught
test: tests/test_attach.py::test_the_stdlib_scanner_agrees_on_the_attachment_leaves
test: tests/test_attach.py::test_the_seeded_attachment_fuzz_finds_no_defect
test: tests/test_attach.py::test_the_attachment_work_is_linear_in_the_parts
test: tests/test_attach.py::test_a_planted_raiser_fails_the_fuzz_with_its_seed
test: tests/test_attach.py::test_a_wrong_manifest_sha_fails_the_gate
test: tests/test_attach.py::test_a_wrong_winner_fails_the_gate
test: tests/test_attach.py::test_a_wrong_disagreement_flag_fails_the_gate
test: tests/test_attach.py::test_a_missing_cid_use_row_fails_the_gate
test: tests/test_attach.py::test_a_wrong_decoded_filename_fails_the_gate
test: tests/test_attach.py::test_a_wrong_decorative_hint_fails_the_gate
test: tests/test_attach.py::test_an_empty_or_vacuous_attach_corpus_fails_the_gate
test: tests/test_attach.py::test_the_five_attachment_facts_are_live_and_compared
test: tests/test_attach.py::test_the_cid_dangling_row_stays_deferred_for_its_finding
test: tests/test_attach.py::test_attach_is_deterministic_across_runs_and_interpreters
test: tests/test_attach.py::test_an_attached_text_file_is_an_attachment_not_a_body_view
test: tests/test_attach.py::test_an_inline_text_part_stays_a_body_view
stop: after the manifest, identity, verdicts and cid sets
```

Allow-list (`turn=1.8`): `emailextract/attach.py` (new), `emailextract/text.py` (the one
`decoded_payload` exposure), `emailextract/selection.py` (the one public `is_body_view`),
`emailextract/evals/l1.py`, `tests/test_attach.py`, `tests/support/stdlib_scanner.py` (extended
with the attachment-leaf comparison), `tests/ledger/label_ledger.json` (an explicit
one-off rewrite of the two changed oracle files' hashes only),
`docs/design/phase1-empirical.md`, `docs/design/phase1-build-spec.md`,
`docs/design/phase1-turn-declarations.md`, and the narrow forced edits
`tests/test_phase0_scope.py` (the new module's name in `EXPECTED_LIBRARY`),
`tests/test_l1_gate.py` (the new `not_yet` count) and `tests/test_turn_declarations.py`
(`"1.8"` in `BUILT_TURNS`). Not `fixtures/**`, not `*.expected.json`, not `model.py`, not
`ids.py`, not `walk.py`, not `versions.py`.

**The turn's stop point.** Turn 1.8 stops after the manifest, the identity, the occurrences, the
classification, the three type verdicts, the cid sets and the decorative hints are green and the
ledgers are updated -- before Turn 1.9 (`assemble.py`, `ingest.py`, `store.py`), Turn 1.6 (the
quote rules) and the phase-1 report.

**Two findings this block records.** (1) `attach.cid_dangling` is **measured and not emitted**:
`attach_cid_dangling` types the row while `html_href_img_remote_and_cid` -- whose own
`not_yet_labelled` annotation names the same case -- types no such row, and the oracle's
`gaps.later` comparison is exact over live ids for every sidecar that labels it, so no live
emission satisfies both frozen sidecars; the measured dangling list rides
`attach.Attachments.dangling` and the row stays `not_yet`. (2) The disagreement and the declared
media type are read at the **container** level the frozen corpus fixes (build-spec decision 25):
a declared OOXML type names the zip container it *is* and a generic `application/octet-stream`
claim names none, while the manifest's `declared_mime` column keeps the header's own case (the
frozen macro-container row types `macroEnabled.12`, not the walker's lowercased form).

## Turn 1.9 -- `assemble.py`, `ingest.py`, `store.py`

```declaration turn=1.9
module: emailextract/assemble.py
module: emailextract/ingest.py
module: emailextract/store.py
module: emailextract/model.py
module: emailextract/ids.py
module: emailextract/versions.py
module: emailextract/__init__.py
module: tests/test_assemble.py
module: tests/test_ingest.py
module: tests/test_store.py
module: tests/ledger/behavior_ledger.json
module: docs/design/phase1-empirical.md
module: docs/design/phase1-build-spec.md
module: docs/design/phase1-turn-declarations.md
test: tests/test_assemble.py::test_every_document_axis_is_not_built_in_phase1
test: tests/test_assemble.py::test_a_built_axis_is_not_the_not_built_marker
test: tests/test_assemble.py::test_the_record_round_trips_through_the_strict_codec
test: tests/test_assemble.py::test_no_record_claims_a_phase2_axis
test: tests/test_assemble.py::test_a_nested_record_read_from_a_store_carries_its_own_axes
test: tests/test_assemble.py::test_the_projection_versions_are_the_constants_names_and_values
test: tests/test_assemble.py::test_part_ids_are_stable_unique_and_content_addressed
test: tests/test_assemble.py::test_every_committed_fixture_assembles_to_a_parsed_record
test: tests/test_assemble.py::test_a_hostile_container_records_its_caps_and_does_not_raise
test: tests/test_assemble.py::test_the_document_key_moves_with_a_projection_version
test: tests/test_assemble.py::test_the_document_key_moves_with_a_limits_field
test: tests/test_assemble.py::test_a_path_or_the_environment_never_moves_the_document_key
test: tests/test_assemble.py::test_the_identity_projection_drops_the_recorded_only_inputs
test: tests/test_assemble.py::test_the_quote_boundaries_round_trip_through_the_codec
test: tests/test_assemble.py::test_the_quote_holder_rows_equal_the_resolvers_rows
test: tests/test_assemble.py::test_resolve_span_maps_a_plain_view_span_to_the_raw_bytes
test: tests/test_assemble.py::test_resolve_span_refuses_where_there_is_no_within_part_byte_map
test: tests/test_assemble.py::test_resolve_span_refuses_a_document_because_it_stores_no_body_text
test: tests/test_assemble.py::test_a_not_built_axis_without_the_marker_is_caught
test: tests/test_ingest.py::test_ingest_of_a_directory_is_sorted_and_deterministic
test: tests/test_ingest.py::test_re_ingest_of_unchanged_bytes_is_a_no_op
test: tests/test_ingest.py::test_the_same_message_id_with_different_bytes_is_not_merged
test: tests/test_ingest.py::test_the_sort_order_is_bytewise_including_a_non_ascii_name
test: tests/test_ingest.py::test_the_same_bytes_under_two_paths_are_one_document_and_two_rows
test: tests/test_ingest.py::test_an_unreadable_file_and_an_over_cap_file_are_recorded_and_the_run_continues
test: tests/test_ingest.py::test_a_non_message_file_is_a_recorded_skip_from_the_entry_point
test: tests/test_ingest.py::test_a_symlinked_directory_is_skipped_and_a_symlinked_file_is_read
test: tests/test_ingest.py::test_a_manifest_row_refuses_an_impossible_outcome
test: tests/test_ingest.py::test_the_manifest_and_the_store_are_byte_identical_across_seeds_and_interpreters
test: tests/test_ingest.py::test_a_path_leaking_into_a_document_key_is_caught
test: tests/test_ingest.py::test_an_unsorted_manifest_is_caught
test: tests/test_ingest.py::test_an_unsorted_manifest_is_sorted_in_the_unmutated_run
test: tests/test_ingest.py::test_a_same_message_id_merge_is_caught
test: tests/test_store.py::test_a_walk_artifact_is_keyed_by_its_versions
test: tests/test_store.py::test_the_document_key_is_the_hashed_inputs_and_nothing_else
test: tests/test_store.py::test_a_document_round_trips_through_the_store
test: tests/test_store.py::test_two_stores_built_from_the_same_inputs_are_byte_identical
test: tests/test_store.py::test_the_projection_version_dropped_from_the_key_is_caught
test: tests/test_contract_msg.py::test_output_schema_version_is_six
stop: after assemble, ingest and store are green end to end, both ledgers are checked and the
stop:   schema bump is recorded -- before Turn 1.10 (the gates over real output, the hostile set,
stop:   the scope test and the close)
```

Allow-list (`turn=1.9`): `emailextract/assemble.py` (new), `emailextract/ingest.py` (new),
`emailextract/store.py`, `emailextract/model.py` (the quote holder fields, `RunRecord.projection_versions`
and the `part_id` docstring), `emailextract/ids.py` (the new closed reason ids only),
`emailextract/versions.py` (`OUTPUT_SCHEMA_VERSION` and its docstring), `emailextract/__init__.py`
(exports), `tests/test_assemble.py` (new), `tests/test_ingest.py` (new), `tests/test_store.py`,
`tests/ledger/behavior_ledger.json` (the appended `contracts` line, via the tool),
`docs/design/phase1-empirical.md`, `docs/design/phase1-build-spec.md`,
`docs/design/phase1-turn-declarations.md`, and the narrow forced edits
`tests/test_contract_phase1.py` (the pinned `OUTPUT_SCHEMA_VERSION`), `tests/test_phase0_scope.py`
(the two new modules in `EXPECTED_LIBRARY`) and `tests/test_turn_declarations.py`
(`"1.9"` in `BUILT_TURNS`). Not `fixtures/**`, not `*.expected.json`, not `walk.py`, not
`parse.py`, not `selection.py`, not `attach.py`, not `text.py`, not `htmltext.py`, not
`htmltree.py`, not `quote/**`, not `evals/**`.

**The turn's stop point.** Turn 1.9 stops after `assemble` composes every stage into the one
`EmailDocument`, `ingest_path` records a deterministic manifest, the store keeps the walk artifact
beside the new document artifact, both ledgers are checked and `OUTPUT_SCHEMA_VERSION` is `"5"` --
before Turn 1.10 (the gates over real output, the hostile set, the scope test and the close).

**The extras this block declares** (allowed, and said): the pinned-version test the schema bump
forces, part ids stable/unique, every committed fixture assembling to a `parsed` record, the
document key moving with a projection version and a `Limits` field, the identity projection, the
quote-boundary holder rows compared against the resolver's own row functions, `resolve_span`'s
positive and refusal cases, the hostile-cap record, the ingest order/outcome/symlink/non-message
cases, the same-bytes-two-paths rule, the manifest row shape, the cross-run/hash-seed/interpreter
determinism digest, and five mutation cases with the anti-vacuity triple (a path in a document
key, a not-built axis without its marker, an unsorted manifest, a same-Message-ID merge, a
projection version dropped from the key). They are declared here and collected, so the turn is
appended to `BUILT_TURNS`.

## Turn 1.10 -- gates over real output, the hostile set, the scope test, close

```declaration turn=1.10
module: emailextract/evals/gates.py
module: emailextract/evals/falsify.py
module: tests/test_phase1_scope.py
module: docs/phase1-report.md
test: tests/test_phase1_gap_gate.py::test_every_phase1_gap_id_has_a_mutation_case
test: tests/test_phase1_gap_gate.py::test_a_dropped_phase1_gap_fails_the_gate
test: tests/test_phase1_gap_gate.py::test_the_mutation_patch_is_reached
test: tests/test_facts_coverage.py::test_every_phase1_fact_meets_its_coverage_floor
test: tests/test_facts_coverage.py::test_at_least_one_sidecar_carries_a_non_trivial_value
test: tests/test_phase1_scope.py::test_no_msg_cfb_routing_recursion_or_threading_exists
test: tests/test_phase1_scope.py::test_the_package_imports_with_no_sibling_and_no_chardet
test: tests/test_phase1_scope.py::test_the_phase1_report_sections_are_present_and_non_empty
test: tests/test_hostile_set.py::test_a_socket_guard_fails_loudly_on_any_fetch
test: tests/test_hostile_set.py::test_work_per_input_byte_is_not_superlinear
test: tests/test_hostile_set.py::test_no_attachment_is_written_under_its_raw_filename
test: tests/test_seeded_splitter_fuzz.py::test_mutants_return_the_declared_failure_type
test: tests/test_seeded_splitter_fuzz.py::test_boundary_mutations_change_no_four_quantity
stop: at the phase's close; the report is the last artifact committed
```

Allow-list (`turn=1.10`): `emailextract/evals/`, `tests/test_phase1_gap_gate.py`,
`tests/test_facts_coverage.py`, `tests/test_phase1_scope.py`, `tests/test_hostile_set.py`,
`tests/test_seeded_splitter_fuzz.py`, `docs/phase1-report.md`,
`docs/design/phase1-turn-declarations.md`. Not `fixtures/**`.

## The verify-empirically experiments: which turn runs each, and where it is recorded

Per operating rule 7, **every measured number carries the command that produced it and a sha256 of the
output**, and a test re-runs it; anything not re-runnable is marked "verify empirically" and is not a
gate input. The eleven experiments of the spec's "Verify empirically" list are assigned below. Unless a
row says otherwise, the result is recorded as a fenced block (command, interpreter, output, output
sha256) in **`docs/design/phase1-empirical.md`**, which the turn appends to. `1.0d` creates that file.

| # | experiment | turn | exact inputs | recorded in | re-run by a test? |
|---|---|---|---|---|---|
| 1 | the HTML parser fingerprint | 1.0d | every HTML fixture, both pinned interpreters | `docs/design/html-parser-experiment.md` (+ the raw run in `phase1-empirical.md`) | **yes** -- `test_the_experiment_runs_over_every_html_fixture` re-runs and compares the hash |
| 2 | a leading BOM: expected a malformed first field today | 1.0d | one inline byte string `EF BB BF` + `From: a@b\r\n\r\n` | `phase1-empirical.md` | no (it describes the *pre*-1.1 walker, which 1.1 changes; recorded-only) |
| 3 | NUL in a header value (one field, `ok`) | 1.0d | `Subject: a\x00b\r\n\r\n` | `phase1-empirical.md` | no (recorded-only; 1.1's test is the gate) |
| 4 | NUL in a name (`unknown`, `headers.malformed_line`) | 1.0d | `Su\x00bject: x\r\n\r\n` | `phase1-empirical.md` | no (recorded-only) |
| 5 | lone CR: the walker, `_iter_lines` and `email.feedparser` split identically | 1.0d | one inline byte string `a\rb\r\nc` through all three | `phase1-empirical.md` | **yes** -- `test_the_splitter_line_starts_equal_iter_lines_over_a_cr_body` (1.4) is the gate; the feedparser half is advisory |
| 6 | an mbox `From ` line at byte 0 | 1.0d | `From ada@example.test Tue Mar  4 08:05:00 2025\r\nFrom: a@b\r\n\r\n` | `phase1-empirical.md` | no (recorded-only; 1.1's `leading_bom`/`mbox_from_line` tests are the gate) |
| 7 | `parsedate_to_datetime` raising on invalid input; naive for `-0000` and a missing zone | 1.3 | four date strings, on 3.11.15 and 3.14.3 | `phase1-empirical.md` | **yes** -- `test_a_reason_id_where_parsedate_to_datetime_raises` |
| 8 | `getaddresses` across patch levels (CVE-2023-27043 `strict`) | 1.2 | the group / empty-group / garbage / trailing-comma inputs, on both interpreters | `phase1-empirical.md` | no (recorded-only; advisory per decision 4) |
| 9 | `headerregistry.AddressHeader` on the same inputs | 1.2 | the same four inputs | `phase1-empirical.md` | no (advisory; fills the spike's missing row) |
| 10 | the offset-map property on the stateless-charset fixtures | 1.4 | the stateless-charset fixtures, both interpreters | `phase1-empirical.md` | **yes** -- the five-part property test in `tests/test_text.py` |
| 11 | the walker's `_header_value` first-win on a duplicate `Content-Type` | 1.1 | `duplicate_content_type_header`'s bytes | `phase1-empirical.md` | **yes** -- `test_a_duplicate_header_records_the_gap` |

Experiments 1 and 10 are **gate inputs** (a test re-runs them); 5 and 11 become gates in their own
turns; 2, 3, 4, 6, 8 and 9 are **recorded-only** -- they describe behaviour that a later turn *changes*
(2, 3, 4, 6) or an advisory comparator (8, 9), so they are not gate inputs and the documents say so.

## Not built in Turn 1.0a

Nothing above runs in Turn 1.0a. This turn writes **documents only**: the design revision
(`email-extraction-design.md`), the registry (`phase0-gaps.md` + the design's registry), this file,
`phase1-facts.md`, `phase1-ledgers.md` and `phase1-fixtures.md`, plus the `label-questions.md`
annotations. No module, test, fixture, sidecar, ledger file or tool is created or changed.

## Turn 1.10a -- corpus agreement: do the corpus, the gates and the floors agree

The plan (`email-remaining-plan-debate.md` table row 6) splits the 1.10 block in two. **1.10a** is the
corpus/gate/floor agreement: measure `document.axes` from the assembled record, wire the quote stage's
gap channel and classify the phase-1 waits, add the `phase1 exit` and phase-1 `gap` gates with their
mutation cases, extend the facts ledger with the coverage artefacts, pin the golden HTML projection,
replace the Phase 0 scope test with the Phase 1 one, and pay the clone-safety debt. **1.10b** is the
hostile set, the superlinearity gate, the filename test, the seeded fuzz and `docs/phase1-report.md`
(its declared tests above -- `test_hostile_set.py`, `test_seeded_splitter_fuzz.py`,
`test_the_phase1_report_sections_are_present_and_non_empty` -- are not this turn's).

```declaration turn=1.10a
module: emailextract/evals/l1.py
module: emailextract/evals/gates.py
module: emailextract/evals/falsify.py
module: emailextract/evals/metrics.py
module: emailextract/evals/__init__.py
module: tests/support/html_projection_hash.py
module: tests/test_phase1_gap_gate.py
module: tests/test_phase1_exit_gate.py
module: tests/test_facts_coverage.py
module: tests/test_facts_ledger.py
module: tests/test_html_projection_golden.py
module: tests/test_phase1_scope.py
module: tests/ledger/facts_ledger.json
module: tests/ledger/phase1_exit.json
module: tests/ledger/html_projection_golden.json
module: tests/ledger/label_ledger.json
module: tests/test_l1_gate.py
module: tests/test_metrics_cli.py
module: tests/test_attach.py
module: tests/test_limits.py
module: tests/test_selection.py
module: tools/runboth.py
module: docs/design/phase1-empirical.md
module: docs/design/phase1-build-spec.md
test: tests/test_phase1_gap_gate.py::test_every_phase1_gap_id_has_a_mutation_case
test: tests/test_phase1_gap_gate.py::test_a_dropped_phase1_gap_fails_the_gate
test: tests/test_phase1_gap_gate.py::test_the_mutation_patch_is_reached
test: tests/test_phase1_gap_gate.py::test_the_committed_corpus_passes_the_gap_gate
test: tests/test_phase1_gap_gate.py::test_the_ids_no_fixture_exercises_are_named
test: tests/test_phase1_gap_gate.py::test_the_unlabelled_emissions_are_reported
test: tests/test_phase1_gap_gate.py::test_the_gate_fails_on_an_empty_corpus
test: tests/test_phase1_gap_gate.py::test_a_subset_corpus_is_reported_but_not_failed_on_completeness
test: tests/test_phase1_gap_gate.py::test_the_metrics_table_reports_the_gap_gate
test: tests/test_phase1_gap_gate.py::test_the_walker_catalogue_still_stands
test: tests/test_facts_coverage.py::test_every_phase1_fact_meets_its_coverage_floor
test: tests/test_facts_coverage.py::test_at_least_one_sidecar_carries_a_non_trivial_value
test: tests/test_facts_coverage.py::test_the_ledger_declares_a_floor_for_every_phase1_fact
test: tests/test_facts_coverage.py::test_the_achieved_counts_ratchet_against_the_ledger
test: tests/test_facts_coverage.py::test_the_zero_labelled_row_facts_are_the_measured_list
test: tests/test_facts_coverage.py::test_the_declared_floors_the_corpus_does_not_meet_are_recorded
test: tests/test_facts_coverage.py::test_the_rebase_record_is_proposed_or_signed
test: tests/test_facts_coverage.py::test_the_effective_floor_is_the_achieved_count_at_the_rebase
test: tests/test_phase1_scope.py::test_no_msg_cfb_routing_recursion_or_threading_exists
test: tests/test_phase1_scope.py::test_the_package_imports_with_no_sibling_and_no_chardet
test: tests/test_phase1_scope.py::test_the_modules_are_exactly_the_phase_1_set
test: tests/test_phase1_scope.py::test_no_library_module_imports_later_phase_machinery
test: tests/test_phase1_scope.py::test_no_module_imports_threading_concurrency_sockets_or_http
test: tests/test_phase1_scope.py::test_no_runtime_dependency_beyond_docextract_core
test: tests/test_phase1_exit_gate.py::test_the_gate_passes_over_the_committed_corpus
test: tests/test_phase1_exit_gate.py::test_the_named_wait_set_matches_the_observed_rows
test: tests/test_phase1_exit_gate.py::test_a_dropped_named_row_fails_the_gate
test: tests/test_phase1_exit_gate.py::test_a_named_row_the_corpus_does_not_wait_on_fails_the_gate
test: tests/test_phase1_exit_gate.py::test_an_unnamed_phase1_wait_fails_the_gate
test: tests/test_phase1_exit_gate.py::test_an_empty_corpus_fails_the_gate
test: tests/test_phase1_exit_gate.py::test_a_vacuous_corpus_fails_the_gate
test: tests/test_phase1_exit_gate.py::test_the_named_set_carries_a_reason_and_the_bytes_evidence
test: tests/test_phase1_exit_gate.py::test_the_ledger_is_shaped_for_a_json_round_trip
test: tests/test_phase1_exit_gate.py::test_the_metrics_table_reports_the_phase1_exit_gate
test: tests/test_phase1_exit_gate.py::test_the_gate_reads_the_corpus_the_tests_read
test: tests/test_html_projection_golden.py::test_the_golden_recomputes_in_process
test: tests/test_html_projection_golden.py::test_a_moved_projection_fails_naming_fixture_and_locator
test: tests/test_html_projection_golden.py::test_the_golden_rows_record_the_interpreter_minor
test: tests/test_html_projection_golden.py::test_the_quote_label_normalisation_table_is_pinned
test: tests/test_html_projection_golden.py::test_a_second_interpreter_is_an_additional_comparison
test: tests/test_html_projection_golden.py::test_a_waiver_is_committed_dated_and_reasoned
test: tests/test_html_projection_golden.py::test_the_golden_carries_its_required_keys
test: tests/test_facts_ledger.py::test_the_coverage_artefacts_are_shaped
stop: at the corpus/gate/floor agreement; the hostile set, the fuzz and the report are Turn 1.10b
```

Allow-list (`turn=1.10a`): `emailextract/evals/{l1,gates,falsify,metrics,__init__}.py`,
`tests/support/html_projection_hash.py`, `tests/test_phase1_gap_gate.py`,
`tests/test_facts_coverage.py`, `tests/test_phase1_scope.py` (new; `tests/test_phase0_scope.py`
deleted), `tests/test_phase1_exit_gate.py` (new), `tests/test_html_projection_golden.py` (new),
`tests/test_facts_ledger.py`, `tests/ledger/{facts_ledger,phase1_exit,html_projection_golden,
label_ledger}.json` (the label ledger: oracle hashes only), the three clone-safety test edits
(`tests/test_attach.py`, `tests/test_limits.py`, `tests/test_selection.py`), `tests/test_l1_gate.py`
and `tests/test_metrics_cli.py` (counts only), `tools/runboth.py`, `docs/design/phase1-empirical.md`,
`docs/design/phase1-build-spec.md`, `docs/design/phase1-turn-declarations.md`. Not `fixtures/**`,
not `*.expected.json`, not any `emailextract/*` module outside `evals/`, not `model.py`, `ids.py`,
`versions.py`, `walk.py`, `docs/phase1-report.md`.

## Turn 1.10b -- hostile input, the seeded splitter fuzz, the licence audit, close

The plan's split (`email-remaining-plan-debate.md` table row 7) makes this the second half of the 1.10
block: **1.10b** is the hostile set, the superlinearity gate, the raw-filename rule, the independent
splitter fuzz, the licence audit and `docs/phase1-report.md` -- which is committed **last**, the
phase's close. No stage version moves: every constant stays where 1.10a left it, and the selection
work counter this turn adds is an observability seam (`selection.WORK`), not a rule change. The
choices the turn forces are build-spec decisions 64-69; the tests declared below are the turn's own,
and the one existing test it *changes* (`tests/test_selection.py::
test_the_html_stages_are_linear_on_a_megabyte_body`, the `perf_counter` timing replaced by an exact
step count) keeps its Turn 1.5 declaration.

```declaration turn=1.10b
module: emailextract/selection.py
module: tests/test_selection.py
module: tests/support/boundary_splitter.py
module: tests/test_seeded_splitter_fuzz.py
module: tests/test_hostile_set.py
module: tests/test_licence_audit.py
module: tests/test_phase1_scope.py
module: tests/test_turn_declarations.py
module: tests/ledger/label_ledger.json
module: docs/phase1-report.md
module: docs/design/phase1-build-spec.md
module: docs/design/phase1-turn-declarations.md
test: tests/test_hostile_set.py::test_a_socket_guard_fails_loudly_on_any_fetch
test: tests/test_hostile_set.py::test_the_hostile_set_is_recorded_and_never_raised
test: tests/test_hostile_set.py::test_work_per_input_byte_is_not_superlinear
test: tests/test_hostile_set.py::test_no_attachment_is_written_under_its_raw_filename
test: tests/test_seeded_splitter_fuzz.py::test_boundary_mutations_change_no_four_quantity
test: tests/test_seeded_splitter_fuzz.py::test_mutants_return_the_declared_failure_type
test: tests/test_licence_audit.py::test_the_licence_is_the_apache_2_0_text_and_notice_states_the_holder
test: tests/test_licence_audit.py::test_pyproject_declares_the_same_licence_and_ships_both_files
test: tests/test_licence_audit.py::test_the_runtime_dependency_is_exactly_docextract_core
test: tests/test_licence_audit.py::test_olefile_is_not_a_declared_dependency
test: tests/test_licence_audit.py::test_notice_and_the_declared_dependencies_agree_both_ways
test: tests/test_licence_audit.py::test_the_audit_records_the_same_licence_ids_as_notice
test: tests/test_licence_audit.py::test_the_audit_fails_on_an_unattributed_dependency_and_on_a_stale_entry
test: tests/test_licence_audit.py::test_no_gpl_lgpl_or_agpl_licence_appears_in_the_audited_files
test: tests/test_licence_audit.py::test_no_declared_dependency_is_a_gpl_distribution
test: tests/test_licence_audit.py::test_the_form_extra_does_not_request_the_agpl_pdf_extra
test: tests/test_phase1_scope.py::test_the_phase1_report_sections_are_present_and_non_empty
stop: at the phase's close; the report is the last artifact committed
```

Allow-list (`turn=1.10b`): `emailextract/selection.py` (the work-counter seam and nothing else),
`tests/test_selection.py` (the one assertion the seam replaces), `tests/support/boundary_splitter.py`
(new), `tests/test_seeded_splitter_fuzz.py` (new), `tests/test_hostile_set.py` (new),
`tests/test_licence_audit.py` (new), `tests/test_phase1_scope.py` (the report test),
`tests/test_turn_declarations.py` (`BUILT_TURNS`), `tests/ledger/label_ledger.json` (the new
`tests/support/` file appended by `tools/update_label_ledger.py`), `docs/phase1-report.md` (new),
`docs/design/phase1-build-spec.md` (decisions 64-69), `docs/design/phase1-turn-declarations.md`.
Not `fixtures/**`, not `*.expected.json`, not any `emailextract/*` module outside `selection.py`,
not `versions.py`, `model.py`, `ids.py`, `walk.py`, not another `tests/support/**` file, not another
`emailextract/evals/**` file.

```declaration turn=1.11
module: emailextract/walk.py
module: tests/support/legacy_walk.py
module: tests/test_walk_iterative.py
module: tests/test_phase1_scope.py
module: tests/test_turn_declarations.py
module: tests/test_readme_examples.py
module: tests/test_html_parser_experiment.py
module: tests/ledger/label_ledger.json
module: README.md
module: CHANGELOG.md
module: MANIFEST.in
module: pyproject.toml
module: .github/workflows/ci.yml
module: .github/workflows/release.yml
module: docs/releasing.md
module: docs/phase1-report.md
module: docs/design/phase1-build-spec.md
module: docs/design/phase1-turn-declarations.md
test: tests/test_walk_iterative.py::test_the_iterative_walker_matches_the_recursive_reference_over_every_fixture
test: tests/test_walk_iterative.py::test_the_iterative_walker_matches_the_recursive_reference_over_seeded_trees
test: tests/test_walk_iterative.py::test_the_recursive_reference_really_is_recursive
test: tests/test_walk_iterative.py::test_a_child_order_mutation_fails_the_differential
test: tests/test_walk_iterative.py::test_a_raised_depth_cap_walks_deep_multipart_without_recursing
test: tests/test_walk_iterative.py::test_a_raised_depth_cap_walks_a_deep_rfc822_chain
test: tests/test_walk_iterative.py::test_the_deep_walk_takes_exact_linear_steps_and_bounded_memory
test: tests/test_readme_examples.py::test_every_python_block_in_the_readme_is_a_marked_example
test: tests/test_readme_examples.py::test_every_readme_example_runs
stop: after the first-release preparation; the reviewer validates, commits and drives the rc release
```

## Turn 1.12 -- a part with no Content-Type is text/plain (RFC 2045 section 5.2)

The reviewer installed the published ``0.1.0rc1`` into a clean venv and ran a plain message with no
``Content-Type`` header: it got no quote analysis and a content fingerprint over the empty string,
because every stage computed the part's media type as ``(part.content_type or
"").strip().lower()`` and saw ``""``. RFC 2045 section 5.2 makes such a part ``text/plain;
charset=us-ascii``; RFC 2046 section 5.1.5 makes a ``multipart/digest`` child ``message/rfc822``.
The turn adds **one** helper (``emailextract/mediatype.py``), routes every stage through it, moves
``QUOTE_RULES_VERSION`` 4 -> 5 (the stages whose output changes: quote boundaries/levels and the
D14 fingerprint), adds seven header-less fixtures with hand-typed sidecars, and refreshes the
coverage ledger. ``OUTPUT_SCHEMA_VERSION``, ``EMAIL_PARSER_VERSION`` and ``DECODE_CHAIN_VERSION``
do **not** move: no record shape and no walker byte changed.

```declaration turn=1.12
module: emailextract/mediatype.py
module: emailextract/assemble.py
module: emailextract/attach.py
module: emailextract/quote/resolve.py
module: emailextract/selection.py
module: emailextract/versions.py
module: tools/make_fixtures.py
module: fixtures/generated/headerless_plain_on_wrote.expected.json
module: fixtures/generated/headerless_plain_gt_only.expected.json
module: fixtures/generated/headerless_plain_mime_version_only.expected.json
module: fixtures/generated/headerless_alternative_text_part.expected.json
module: fixtures/generated/headerless_mixed_text_and_attachment.expected.json
module: fixtures/generated/headerless_digest_child.expected.json
module: fixtures/generated/headerless_plain_8bit.expected.json
module: tests/test_mediatype.py
module: tests/test_headerless_part.py
module: tests/test_phase1_scope.py
module: tests/test_turn_declarations.py
module: tests/test_l1_gate.py
module: tests/test_labels.py
module: tests/test_metrics_cli.py
module: tests/test_no_silent_drop.py
module: tests/test_behavior_ledger.py
module: tests/test_quote_text.py
module: tests/test_quote_dom.py
module: tests/test_ingest.py
module: tests/ledger/behavior_ledger.json
module: tests/ledger/corpus.json
module: tests/ledger/facts_ledger.json
module: tests/ledger/label_ledger.json
module: README.md
module: CHANGELOG.md
module: docs/phase1-report.md
module: docs/design/phase1-build-spec.md
module: docs/design/phase1-empirical.md
module: docs/design/phase1-turn-declarations.md
test: tests/test_mediatype.py::test_the_declared_type_is_lowercased_and_parameter_stripped
test: tests/test_mediatype.py::test_an_absent_content_type_defaults_to_text_plain
test: tests/test_mediatype.py::test_an_absent_content_type_under_multipart_digest_defaults_to_message_rfc822
test: tests/test_mediatype.py::test_a_present_but_empty_content_type_keeps_the_walkers_reading
test: tests/test_mediatype.py::test_effective_media_type_in_resolves_the_parent_from_the_parts_map
test: tests/test_mediatype.py::test_the_helper_is_a_pure_function_of_the_part_and_the_parent_media
test: tests/test_headerless_part.py::test_the_reproduction_gets_the_quote_boundary_its_explicit_twin_gets
test: tests/test_headerless_part.py::test_every_single_part_headerless_fixture_agrees_with_its_explicit_twin
test: tests/test_headerless_part.py::test_the_headerless_alternative_child_agrees_with_its_explicit_twin
test: tests/test_headerless_part.py::test_the_headerless_inline_text_body_agrees_with_its_explicit_twin
test: tests/test_headerless_part.py::test_the_content_fingerprint_of_a_headerless_message_is_not_the_empty_digest
test: tests/test_headerless_part.py::test_the_digest_child_default_is_message_rfc822_and_not_text_plain
test: tests/test_headerless_part.py::test_no_module_outside_the_helper_computes_a_media_type_by_hand
test: tests/test_headerless_part.py::test_the_helper_returning_empty_for_an_absent_content_type_fails_the_reproduction
test: tests/test_headerless_part.py::test_a_stage_bypassing_the_helper_loses_the_headerless_boundary
test: tests/test_headerless_part.py::test_the_fingerprint_default_is_not_ignored
stop: after the fix, its labels and the refreshed ledgers; the reviewer audits the labels against the bytes and publishes 0.1.0rc2
```

Allow-list (``turn=1.12``): ``emailextract/mediatype.py`` (new), the call sites that computed a
media type (``assemble.py``, ``attach.py``, ``quote/resolve.py``, ``selection.py``),
``emailextract/versions.py`` (``QUOTE_RULES_VERSION`` 4 -> 5), ``tools/make_fixtures.py`` (the
seven fixtures), ``fixtures/generated/headerless_*.eml`` (new), the seven new sidecars,
``tests/test_mediatype.py`` and ``tests/test_headerless_part.py`` (new), the narrow edits to the
corpus-count tests this forces (``test_l1_gate.py``, ``test_labels.py``, ``test_metrics_cli.py``,
``test_no_silent_drop.py``, ``test_behavior_ledger.py``, ``test_quote_text.py``,
``test_quote_dom.py``, ``test_ingest.py``, ``test_phase1_scope.py``), the fixtures census and the two
scanner comparisons the new fixtures join (``test_fixture_census.py`` and its catalogue section in
``docs/design/phase1-fixtures.md``, ``test_attach.py::ATTACHMENT_SCANNER_EXCLUSIONS``,
``test_stdlib_header_scanner.py::CONTENT_TYPE_EXCLUSIONS`` and the one new closed reason
``headerless_default`` in ``tests/support/stdlib_scanner.py``), ``test_turn_declarations.py``
(``BUILT_TURNS``), the ledgers (``behavior_ledger.json``/``corpus.json``/
``label_ledger.json`` via the repo's tools, additions only -- with the one hand-edited
``stdlib_scanner.py`` hash, since a recorded file changed -- and ``facts_ledger.json`` refreshed and
``html_projection_golden.json`` re-recorded because the corpus grew), ``README.md``, ``CHANGELOG.md``,
``docs/phase1-report.md``, ``docs/design/phase1-build-spec.md``, ``docs/design/phase1-empirical.md``
and ``docs/design/phase1-turn-declarations.md``. Not ``emailextract/walk.py``, ``parse.py``,
``model.py``, ``ids.py``, ``emailextract/evals/**``, ``pyproject.toml``, or any existing fixture
or sidecar.

## Turn 1b.0c -- the mirrored `.eml` golden declaration

The Phase 1b declaration blocks live in `docs/design/phase1b-ledgers.md`. Until Turn 1b.10
extends `tests/test_turn_declarations.py` to read that file **alongside** this one, the collection
test only reads this file, so Turn 1b.0c's block is mirrored here verbatim (verbatim so that
Turn 1b.10, reading both files, sees one block per turn and may simply drop the mirror).

```declaration turn=1b.0c
module: tests/golden/eml_golden.json
module: tools/update_eml_golden.py
module: tests/test_eml_golden.py
test: tests/test_eml_golden.py::test_the_golden_matches_the_committed_corpus
test: tests/test_eml_golden.py::test_the_golden_pins_the_document_walk_spans_caps_and_store_bytes
test: tests/test_eml_golden.py::test_the_golden_is_not_regenerated_silently
test: tests/test_eml_golden.py::test_the_golden_checks_both_interpreters_with_a_recorded_waiver
test: tests/test_eml_golden.py::test_a_changed_measured_value_fails_the_golden
test: tests/test_eml_golden.py::test_a_changed_schema_version_alone_is_the_permitted_move
test: tests/test_eml_golden.py::test_the_golden_covers_every_committed_eml_fixture
test: tests/test_eml_golden.py::test_the_golden_header_names_the_corpus_and_schema_version
test: tests/test_eml_golden.py::test_resolve_span_samples_are_the_identity_guard
test: tests/test_eml_golden.py::test_the_golden_file_is_listed_in_the_label_ledger
stop: after the golden is captured and committed, before any frozen-module edit (rule 2)
```

## Turn 1b.1 -- the bump and the eight provenance points (mirrored)

Turn 1b.1's block is mirrored here from `docs/design/phase1b-ledgers.md` (the Phase 1b blocks live
there until Turn 1b.10 folds both files together). `container.py` and `__init__.py` joined the
allow-list (the span-table vocabulary and the new exports); `test_named_error_reasons_drop_cfb_msg_unsupported`
is renamed `test_named_error_reasons_gain_the_two_cfb_faults` (D3).

```declaration turn=1b.1
module: emailextract/model.py
module: emailextract/versions.py
module: emailextract/ids.py
module: emailextract/walk.py
module: emailextract/text.py
module: emailextract/assemble.py
module: emailextract/parse.py
module: emailextract/store.py
module: emailextract/container.py
module: emailextract/__init__.py
module: tests/support/fake_msg_container.py
module: tests/golden/eml_golden.json
module: tests/test_contract_msg.py
module: tests/test_provenance_points.py
test: tests/test_contract_msg.py::test_container_stream_ref_shape_and_round_trip
test: tests/test_contract_msg.py::test_container_stream_ref_invariants_raise
test: tests/test_contract_msg.py::test_a_synthetic_ref_carries_no_offsets
test: tests/test_contract_msg.py::test_embedded_summary_shape_and_defaults
test: tests/test_contract_msg.py::test_the_cfb_cap_reasons_join_the_skipped_row
test: tests/test_contract_msg.py::test_named_error_reasons_gain_the_two_cfb_faults
test: tests/test_contract_msg.py::test_verbatim_reasons_gain_container_stream
test: tests/test_contract_msg.py::test_output_schema_version_is_six
test: tests/test_eml_golden.py::test_the_bump_moved_only_the_version_and_the_null_keys
test: tests/test_provenance_points.py::test_the_assembler_fills_stream_ref_from_the_span_table
test: tests/test_provenance_points.py::test_part_id_is_kind_gated_and_framing_length_independent
test: tests/test_provenance_points.py::test_two_framing_lengths_give_identical_part_ids
test: tests/test_provenance_points.py::test_the_eml_part_ids_are_byte_identical
test: tests/test_provenance_points.py::test_resolve_span_returns_a_stream_ref_for_a_span_table_container
test: tests/test_provenance_points.py::test_resolve_span_still_refuses_a_virtual_offset
test: tests/test_provenance_points.py::test_analyse_part_forces_container_stream_part_level
test: tests/test_provenance_points.py::test_encoding_source_is_overwritten_from_the_ladder_map
test: tests/test_provenance_points.py::test_cap_declared_size_copies_the_real_stream_size
test: tests/test_provenance_points.py::test_the_store_persists_sectors_and_the_source_only_span_table
test: tests/test_provenance_points.py::test_the_source_only_span_table_recomputes_the_virtual_offsets
test: tests/test_provenance_points.py::test_adding_a_cfb_msg_document_changes_no_eml_store_byte
test: tests/test_provenance_points.py::test_parse_opens_a_cfb_container_instead_of_refusing
test: tests/test_provenance_points.py::test_the_eml_default_branch_is_unchanged
test: tests/test_provenance_points.py::test_the_value_codec_seam_defaults_to_latin_1
test: tests/test_provenance_points.py::test_walk_msg_matches_walk_of_the_equivalent_eml_modulo_provenance
test: tests/test_provenance_points.py::test_limits_fingerprint_is_unchanged_by_the_bump
stop: after the golden re-check (the bump and the eight provenance points green against FakeMsgContainer)
```

## Turn 1b.2 -- the CFB writer, the first `.msg` fixtures and the `olefile` oracle (mirrored)

Turn 1b.2's block is mirrored here from `docs/design/phase1b-ledgers.md` (the Phase 1b blocks live
there until Turn 1b.10 folds both files together). Two `tests/support/` modules were added (the
hand-typed construction tables and the raw-bytes inspector), and one test beyond the block's nine --
the determinism check the brief asks for. `tests/test_licence_audit.py`, `tests/test_container.py`
and `tests/test_fixture_census.py` are edited in place, not added to; the licence-audit test
`test_olefile_is_not_a_declared_dependency` keeps its name (``docs/phase1-report.md`` cites it) but
its assertion flips to "declared under ``[dev]`` only".

```declaration turn=1b.2
module: tools/cfb_writer.py
module: tools/make_msg_fixtures.py
module: tests/support/msg_construction.py
module: tests/support/cfb_raw.py
module: tests/support/olefile_oracle.py
module: tests/test_msg_fixtures.py
module: tests/test_olefile_oracle.py
test: tests/test_msg_fixtures.py::test_the_writer_output_is_frozen_by_sha256
test: tests/test_msg_fixtures.py::test_the_writer_rebuilds_the_same_bytes_under_any_hash_seed
test: tests/test_msg_fixtures.py::test_no_real_message_enters_the_repository
test: tests/test_msg_fixtures.py::test_every_fixture_matches_its_construction_table
test: tests/test_msg_fixtures.py::test_the_v4_file_uses_4096_byte_sectors
test: tests/test_msg_fixtures.py::test_the_mini_cutoff_trio_is_4095_4096_4097
test: tests/test_msg_fixtures.py::test_the_outlook_layout_fixture_is_typed_from_b1_b4
test: tests/test_msg_fixtures.py::test_the_writer_imports_no_reader_and_no_olefile
test: tests/test_olefile_oracle.py::test_olefile_agrees_on_every_well_formed_fixture
test: tests/test_olefile_oracle.py::test_the_oracle_scope_excludes_hostile_mutants
test: tests/test_olefile_oracle.py::test_the_oracle_records_where_it_is_lenient
stop: after the writer output is frozen and the oracle test is green
```

Turn 1b.3 adds the package's own CFB reader (`emailextract/cfb.py`), the caps, sector
classification, the four new fixtures (`msg_difat_extended`, `msg_fat_cycle`,
`msg_directory_loop`, `msg_truncated_stream`), the hostile set and the seeded fuzz. The
block below is the `turn=1b.3` block from `phase1b-ledgers.md`; the three checks the brief
asks for beyond the declared seventeen (the `olefile` cross-check, the vocabulary/leaf
parity check and the hash-seed determinism check) are declared here as their own tests, so
that the "an undeclared test fails" rule keeps holding. `tests/test_olefile_oracle.py` is
untouched: its loop is driven by `make_msg_fixtures.FIXTURE_NAMES`, which this turn keeps
to the **well-formed** set (the five from 1b.2 plus `msg_difat_extended`), with the three
hostile fixtures named separately (`HOSTILE_FIXTURE_NAMES`).

```declaration turn=1b.3
module: emailextract/cfb.py
module: tools/make_msg_fixtures.py
module: tests/support/msg_construction.py
module: tests/support/cfb_raw.py
module: tests/support/olefile_oracle.py
module: tests/test_cfb.py
module: tests/test_cfb_hostile.py
module: tests/test_cfb_fuzz.py
module: tests/test_sector_accounting.py
test: tests/test_cfb.py::test_parse_header_reads_v3_and_v4
test: tests/test_cfb.py::test_walk_difat_and_read_fat
test: tests/test_cfb.py::test_read_minifat_and_the_cutoff
test: tests/test_cfb.py::test_walk_directory_and_case_insensitive_lookup
test: tests/test_cfb.py::test_read_stream_returns_bytes_and_fault
test: tests/test_cfb.py::test_read_stream_never_raises
test: tests/test_cfb.py::test_classify_sectors_assigns_every_sector
test: tests/test_cfb.py::test_check_caps_reports_the_three_cfb_caps
test: tests/test_cfb.py::test_the_cfb_reader_and_olefile_agree_on_every_well_formed_fixture
test: tests/test_cfb.py::test_the_cfb_vocabulary_matches_the_walk_and_parse_contract
test: tests/test_cfb_hostile.py::test_a_fat_cycle_is_one_streams_fault
test: tests/test_cfb_hostile.py::test_a_directory_loop_is_a_named_error
test: tests/test_cfb_hostile.py::test_an_unsupported_header_is_a_named_error
test: tests/test_cfb_hostile.py::test_magic_without_properties_is_not_a_message
test: tests/test_cfb_hostile.py::test_the_extended_difat_is_read_through_and_flagged
test: tests/test_cfb_fuzz.py::test_every_mutant_returns_a_closed_failure_or_the_same_document
test: tests/test_cfb_fuzz.py::test_the_work_per_byte_budget_holds
test: tests/test_cfb_fuzz.py::test_the_numbers_are_stable_across_hash_seeds
test: tests/test_sector_accounting.py::test_the_eight_classes_sum_to_the_file_length
test: tests/test_sector_accounting.py::test_free_and_slack_are_explicit
test: tests/test_sector_accounting.py::test_a_cyclic_chain_is_visible_as_unaccounted
stop: after the hostile set and the seeded fuzz, before MAPI
```

```declaration turn=1b.4
module: emailextract/mapi.py
module: tools/make_msg_fixtures.py
module: tests/support/msg_construction.py
module: tests/support/mapi_table.py
module: tests/test_mapi.py
module: tests/test_mapi_ladder.py
module: tests/test_mapi_hostile.py
test: tests/test_mapi.py::test_property_tables_use_the_32_and_8_byte_headers
test: tests/test_mapi.py::test_entry_decode_fixed_variable_and_storage_backed
test: tests/test_mapi.py::test_the_class_gate_records_the_class_verbatim
test: tests/test_mapi.py::test_named_properties_are_recognised_not_resolved
test: tests/test_mapi.py::test_recipients_are_read_from_the_recipient_tables
test: tests/test_mapi.py::test_an_unknown_tag_is_hex_only
test: tests/test_mapi.py::test_the_class_gate_stops_before_recipients_and_properties
test: tests/test_mapi.py::test_the_handbuilt_outlook_layout_matches_the_b1_b4_values
test: tests/test_mapi_ladder.py::test_the_ladder_reads_both_code_pages_as_fixed_entries
test: tests/test_mapi_ladder.py::test_internet_cpid_wins_over_message_cpid
test: tests/test_mapi_ladder.py::test_the_trailing_nul_is_stripped_and_recorded
test: tests/test_mapi_ladder.py::test_001e_goes_through_the_ladder_and_001f_is_utf16le
test: tests/test_mapi_ladder.py::test_ascii_and_utf8_rungs_record_their_source
test: tests/test_mapi_ladder.py::test_multivalued_strings_keep_every_value
test: tests/test_mapi_hostile.py::test_a_lone_surrogate_is_recorded_not_raised
test: tests/test_mapi_hostile.py::test_an_odd_length_utf16_stream_is_recorded_not_raised
test: tests/test_mapi_hostile.py::test_a_recipient_count_mismatch_is_recorded
test: tests/test_mapi_hostile.py::test_every_property_mutant_returns_a_closed_message
test: tests/test_mapi_hostile.py::test_the_mapi_work_bound_holds
test: tests/test_mapi_hostile.py::test_the_mutant_numbers_are_stable_across_hash_seeds
test: tests/test_mapi_hostile.py::test_the_mapi_vocabulary_matches_the_registry_model_and_imports
stop: after the ladder, the class gate and the recipients, before the container
```

```declaration turn=1b.5
module: emailextract/msgcontainer.py
module: emailextract/attach.py
module: emailextract/parse.py
module: tests/test_msgcontainer.py
module: tests/test_msg_headers.py
module: tests/test_msg_body.py
test: tests/test_msgcontainer.py::test_the_virtual_bytes_and_the_span_table_agree
test: tests/test_msgcontainer.py::test_the_container_publishes_no_virtual_offset_to_a_record
test: tests/test_msgcontainer.py::test_container_hash_addresses_the_cfb_file
test: tests/test_msgcontainer.py::test_container_facts_carry_the_fixed_key_list
test: tests/test_msgcontainer.py::test_the_span_table_row_shape_is_the_contract
test: tests/test_msgcontainer.py::test_the_projection_is_deterministic_across_hash_seeds
test: tests/test_msgcontainer.py::test_a_seeded_fuzz_of_the_projection_closes
test: tests/test_msgcontainer.py::test_the_hostile_fixtures_and_a_forced_cap_go_through_the_container
test: tests/test_msgcontainer.py::test_two_framing_lengths_give_identical_part_ids_and_records
test: tests/test_msg_headers.py::test_headers_come_from_the_007d_stream_in_order
test: tests/test_msg_headers.py::test_the_utf8_codec_carries_the_real_header_text
test: tests/test_msg_headers.py::test_no_transport_headers_yields_no_synthesized_headers
test: tests/test_msg_headers.py::test_the_transport_header_is_canonical_and_the_property_is_kept
test: tests/test_msg_headers.py::test_msg_non_ipm_note_and_msg_signed_class_through_the_container
test: tests/test_msg_body.py::test_a_pass_through_html_leaf_is_never_exact
test: tests/test_msg_body.py::test_a_plain_leaf_is_reencoded_and_container_stream
test: tests/test_msg_body.py::test_selection_picks_html_over_plain
test: tests/test_msg_body.py::test_sector_accounting_sums_to_the_file_length_end_to_end
test: tests/test_msg_body.py::test_the_same_message_as_eml_and_msg_differs_only_where_d14_says
stop: after headers and one HTML body end to end, with the golden still green
```

Allow-list (`turn=1b.5`): `emailextract/msgcontainer.py`, `emailextract/parse.py`,
`emailextract/assemble.py`, `emailextract/walk.py`, `fixtures/msg/`,
`tests/test_msgcontainer.py`, `tests/test_msg_headers.py`, `tests/test_msg_body.py`,
`tests/ledger/label_ledger.json`, `tests/ledger/behavior_ledger.json`,
`docs/design/phase1b-ledgers.md` -- **plus** the brief's named additions, written here in
the same turn: `emailextract/ingest.py`, `tools/make_msg_fixtures.py`,
`tests/support/msg_construction.py`, `tests/support/mapi_table.py`, `tests/test_msg_fixtures.py`,
`tests/test_mapi.py` (the D9 test only), `tests/test_parse_entry.py`, `tests/test_ingest.py`,
`tests/test_phase1_scope.py` (`EXPECTED_LIBRARY` gains `"msgcontainer.py"`; the import-ban
list is unchanged), `tests/test_fixture_census.py` (the Family F rows and the 1b.5 count),
`tests/test_turn_declarations.py` (`BUILT_TURNS` gains `"1b.5"`), `docs/design/phase1-turn-declarations.md`,
`docs/design/phase1b-fixtures.md`, `docs/design/msg-architecture.md`, and two files the brief's
list omitted but the wiring forces: `tests/test_contract_msg.py` (the `NAMED_ERROR_REASONS`
tuple) and `tests/test_cfb.py` (the handbuilt fixture's mini-sector hex pin).

```declaration turn=1b.6
module: tests/test_msg_message_facts.py
module: tests/test_msg_recipients.py
module: tests/test_msg_time.py
test: tests/test_msg_message_facts.py::test_subject_sender_and_class_are_mapi_properties
test: tests/test_msg_message_facts.py::test_the_property_versus_header_conflict_pair_is_recorded
test: tests/test_msg_message_facts.py::test_message_class_is_recorded_verbatim
test: tests/test_msg_recipients.py::test_recipients_are_facts_beside_the_headers
test: tests/test_msg_recipients.py::test_display_only_and_ex_recipients_are_recorded
test: tests/test_msg_time.py::test_time_properties_are_flat_hex_keys
test: tests/test_msg_time.py::test_the_filetime_hex_is_lossless_and_canonical
test: tests/test_msg_time.py::test_no_timeevent_is_emitted
test: tests/test_msg_message_facts.py::test_the_class_gate_leaves_no_message_facts
test: tests/test_msg_message_facts.py::test_the_observation_gaps_are_mapped_once_each
test: tests/test_msg_message_facts.py::test_the_facts_are_deterministic_across_hash_seeds
test: tests/test_msg_message_facts.py::test_a_seeded_fuzz_of_the_message_facts_closes
test: tests/test_msg_recipients.py::test_the_recipient_records_match_the_olefile_oracle
test: tests/test_msg_recipients.py::test_recipient_count_is_the_directory_count_not_the_declared_count
test: tests/test_msg_recipients.py::test_a_faulted_recipient_row_is_the_recipient_table_unreadable_gap
test: tests/test_msg_time.py::test_the_filetime_rendering_truncates_the_sub_second_part
test: tests/test_msg_time.py::test_the_filetime_epoch_renders_with_no_sentinel
test: tests/test_msg_time.py::test_a_filetime_beyond_the_year_range_is_unrepresentable
test: tests/test_msg_time.py::test_the_date_header_is_kept_distinct_from_the_time_properties
stop: after the message-level facts and the time facts
```

Allow-list (`turn=1b.6`): `emailextract/msgcontainer.py`, `emailextract/assemble.py`,
`tests/test_msg_message_facts.py`, `tests/test_msg_recipients.py`, `tests/test_msg_time.py`,
`tests/ledger/label_ledger.json`, `docs/design/phase1b-ledgers.md` -- **plus** the brief's named
additions, written here in the same turn: `emailextract/mapi.py` (the D2 `KNOWN_TAGS` rows only),
`fixtures/msg/`, `tools/make_msg_fixtures.py`, `tests/support/msg_construction.py`,
`tests/support/mapi_table.py`, `tests/support/olefile_oracle.py`, `tests/test_msg_fixtures.py`,
`tests/test_mapi.py`, `tests/test_fixture_census.py`, `tests/test_turn_declarations.py`,
`docs/design/phase1-turn-declarations.md`, `docs/design/phase1b-fixtures.md`,
`docs/design/msg-architecture.md`, `docs/design/phase0-gaps.md`.


```declaration turn=1b.7
module: emailextract/mapi.py
module: emailextract/msgcontainer.py
module: tests/test_msg_attachments.py
module: tests/test_msg_embedded.py
test: tests/test_msg_attachments.py::test_a_by_value_attachment_is_read
test: tests/test_msg_attachments.py::test_the_filename_ladder_is_long_over_short_over_display
test: tests/test_msg_attachments.py::test_a_hostile_filename_is_never_a_path
test: tests/test_msg_attachments.py::test_cid_and_hidden_flags_feed_the_attach_stage
test: tests/test_msg_attachments.py::test_reference_methods_are_recorded_and_dropped_unsupported
test: tests/test_msg_attachments.py::test_zero_size_and_the_mini_cutoff_trio
test: tests/test_msg_embedded.py::test_an_embedded_message_carries_an_embedded_summary
test: tests/test_msg_embedded.py::test_the_storage_tree_sha256_is_a_canonical_walk
test: tests/test_msg_embedded.py::test_beyond_depth_one_is_the_depth_cap
test: tests/test_msgcontainer.py::test_a_body_or_transport_stream_fault_is_the_registered_truncated_gap
test: tests/test_msg_attachments.py::test_a_message_without_attachments_projects_as_before
test: tests/test_msg_attachments.py::test_two_framing_lengths_give_identical_part_ids_and_records_with_an_attachment
test: tests/test_msg_attachments.py::test_the_cross_container_pair_differs_only_where_d14_says
test: tests/test_msg_attachments.py::test_every_attachment_stream_row_agrees_with_the_read_stream
test: tests/test_msg_attachments.py::test_the_filename_round_trips_through_the_attach_stage
test: tests/test_msg_attachments.py::test_duplicate_filenames_and_cids_reach_the_existing_gaps
test: tests/test_msg_attachments.py::test_the_hostile_attachment_cases_go_through_the_container
test: tests/test_msg_attachments.py::test_no_reference_is_followed
test: tests/test_msg_attachments.py::test_the_attachment_facts_are_deterministic_across_hash_seeds
test: tests/test_msg_attachments.py::test_a_seeded_fuzz_of_the_attachment_tables_closes
test: tests/test_msg_embedded.py::test_the_embedded_table_header_size_is_the_oxmsg_24
test: tests/test_msg_embedded.py::test_no_deeper_embedded_table_is_read
stop: after attachments and the embedded summary
```

```declaration turn=1b.8
module: emailextract/rtf.py
module: emailextract/msgcontainer.py
module: tests/test_msg_rtf.py
module: tests/support/rtf_compress.py
module: tests/support/msg_construction.py
module: tools/make_msg_fixtures.py
test: tests/test_msg_rtf.py::test_lzfu_decompresses_and_checks_the_header_size_and_crc
test: tests/test_msg_rtf.py::test_mela_uncompressed_is_accepted
test: tests/test_msg_rtf.py::test_a_bad_crc_is_a_truncated_stream
test: tests/test_msg_rtf.py::test_the_rtf_stream_is_recorded_with_no_body_view
test: tests/test_msg_rtf.py::test_rtf_to_text_unsupported_is_emitted
test: tests/test_msg_rtf.py::test_no_rtf_encapsulation_refused_id_exists
test: tests/test_msg_rtf.py::test_the_decoder_and_compressor_agree_on_the_constants
test: tests/test_msg_rtf.py::test_hand_typed_vectors_decode_byte_for_byte
test: tests/test_msg_rtf.py::test_a_round_trip_through_both_encoders
test: tests/test_msg_rtf.py::test_each_fault_is_named_with_its_reason_and_gap
test: tests/test_msg_rtf.py::test_a_hostile_header_is_bounded_and_quick
test: tests/test_msg_rtf.py::test_the_maximal_expansion_stays_within_the_work_bound
test: tests/test_msg_rtf.py::test_zero_and_short_rtf_streams
test: tests/test_msg_rtf.py::test_rtf_facts_is_plain_data_and_hash_seed_independent
test: tests/test_msg_rtf.py::test_no_body_view_derives_from_rtf
test: tests/test_msg_rtf.py::test_a_seeded_fuzz_of_the_rtf_stream_closes
test: tests/test_msg_rtf.py::test_the_rtf_decode_memory_is_bounded
test: tests/test_msg_rtf.py::test_the_existing_fixtures_projection_is_unchanged
test: tests/test_msg_rtf.py::test_the_prebuf_is_the_207_byte_text_of_the_specification
test: tests/test_msg_rtf.py::test_the_crc_is_the_raw_table_crc_not_zlib
test: tests/test_msg_rtf.py::test_a_real_lzfu_vector_decodes_exactly
test: tests/test_msg_rtf.py::test_a_real_mela_vector_is_accepted
stop: after the RTF decompress-and-record minimum (RTF-to-text stays a gap)
```

```declaration turn=1b.9
module: tests/test_msg_cross_container.py
module: tests/test_msg_outlook_layout.py
module: tests/test_msg_encodings.py
module: tests/support/msg_construction.py
module: tools/make_msg_fixtures.py
test: tests/test_msg_cross_container.py::test_the_pair_has_different_container_hash_and_equal_body_digest
test: tests/test_msg_cross_container.py::test_the_pair_is_one_document_shape_modulo_d14
test: tests/test_msg_cross_container.py::test_the_pair_with_a_plain_only_view_is_no_candidate
test: tests/test_msg_outlook_layout.py::test_the_handbuilt_layout_matches_the_construction_table
test: tests/test_msg_outlook_layout.py::test_the_handbuilt_layout_is_not_writer_defaults
test: tests/test_msg_encodings.py::test_001e_code_pages_1252_20127_28591_65001
test: tests/test_msg_encodings.py::test_internet_versus_message_codepage_disagreement
test: tests/test_msg_encodings.py::test_non_bmp_surrogate_pairs_survive
test: tests/test_msg_encodings.py::test_the_utf8_bom_and_lf_only_headers
test: tests/test_msg_encodings.py::test_all_five_rungs_are_covered_by_a_committed_msg
test: tests/test_msg_encodings.py::test_a_multivalued_string_keeps_every_value_in_order
test: tests/test_msg_encodings.py::test_a_string8_body_projects_as_utf8_with_the_ladder_rung
test: tests/test_msg_encodings.py::test_the_two_hostile_utf16_shapes_go_through_the_container
test: tests/test_msg_encodings.py::test_a_seeded_fuzz_of_the_string8_bytes_closes
test: tests/test_msg_cross_container.py::test_the_pair_is_never_deduped_by_raw_hash
test: tests/test_msg_cross_container.py::test_the_pair_is_deterministic_across_hash_seeds
stop: after the cross-container pair, the Outlook layout and the encodings
```

Allow-list (`turn=1b.9`): `emailextract/msgcontainer.py`, `emailextract/mapi.py`, `fixtures/msg/`,
`tests/test_msg_cross_container.py`, `tests/test_msg_outlook_layout.py`, `tests/test_msg_encodings.py`,
`tests/ledger/label_ledger.json`, `docs/design/phase1b-ledgers.md` -- **plus** the brief's named
additions, written here in the same turn: `tools/make_msg_fixtures.py`, `tests/support/msg_construction.py`,
`tests/test_msg_fixtures.py`, `tests/test_fixture_census.py`, `tests/test_turn_declarations.py`,
`docs/design/phase1-turn-declarations.md`, `docs/design/phase1b-fixtures.md` (the D7 corrections and the D1
pair note), `docs/design/msg-architecture.md` (a short section on the pair and the layout proof).
**`emailextract/msgcontainer.py` changes only to fix the one defect the non-BMP test exposes** (the
transport row's UTF-16 source span). **`behavior_ledger.json` and `versions.py` are permissions, not duties.**

Allow-list (`turn=1b.8`): `emailextract/mapi.py`, `emailextract/msgcontainer.py`, `fixtures/msg/`,
`tests/test_msg_rtf.py`, `tests/ledger/label_ledger.json`, `docs/design/phase1b-ledgers.md` -- **plus** the
brief's named additions, written here in the same turn: `emailextract/rtf.py` (new),
`tests/support/rtf_compress.py` (new), `tests/support/msg_construction.py`, `tools/make_msg_fixtures.py`,
`tests/test_phase1_scope.py` (`EXPECTED_LIBRARY`, `rtf.py`), `tests/test_msg_fixtures.py`,
`tests/test_fixture_census.py`, `tests/test_turn_declarations.py`, `docs/design/phase1-turn-declarations.md`,
`docs/design/phase1b-fixtures.md`, `docs/design/msg-architecture.md`, `docs/design/phase0-gaps.md` (only if a
registry sentence is wrong).

Fix (`turn=1b.8`, `phase1b-turn-1b.8-fix-brief.md`, uncommitted tree): the 207-byte `PREBUF`, the
raw-table CRC, the `crc_kind` field and the `MELA` CRC rule in `emailextract/rtf.py`; the single-source
constants and two **real** vectors (`emailextract/rtf.py`, `tests/support/rtf_compress.py`,
`tests/test_msg_rtf.py`); the rebuilt three RTF fixtures + `SHA256SUMS`; the
`tests/ledger/label_ledger.json` re-record; the four new declared tests
(`test_the_prebuf_is_the_207_byte_text_of_the_specification`,
`test_the_crc_is_the_raw_table_crc_not_zlib`, `test_a_real_lzfu_vector_decodes_exactly`,
`test_a_real_mela_vector_is_accepted`); and a short "fix" subsection in the 1b.8 outcome note
(`docs/design/phase1b-ledgers.md`). `emailextract/msgcontainer.py` is untouched (the new field does not
reach it).

Allow-list (`turn=1b.7`): `emailextract/mapi.py`, `emailextract/msgcontainer.py`, `emailextract/attach.py`,
`fixtures/msg/`, `tests/test_msg_attachments.py`, `tests/test_msg_embedded.py`,
`tests/ledger/label_ledger.json`, `docs/design/phase1b-ledgers.md` -- **plus** the brief's named
additions, written here in the same turn: `emailextract/assemble.py` (the D6 gated edit only),
`tools/make_msg_fixtures.py`, `tests/support/msg_construction.py`, `tests/support/mapi_table.py`,
`tests/support/olefile_oracle.py`, `tests/test_mapi.py`, `tests/test_msg_fixtures.py`,
`tests/test_msgcontainer.py` and `tests/test_msg_body.py` (**only** for the D0.1 fault-gap id fix,
each line named), `tests/test_fixture_census.py`, `tests/test_turn_declarations.py`,
`docs/design/phase1-turn-declarations.md`, `docs/design/phase1b-fixtures.md`,
`docs/design/phase1b-ledgers.md`, `docs/design/phase1b-facts.md` (the method-2 sentence only),
`docs/design/msg-architecture.md`, `docs/design/phase0-gaps.md` (only if a registry sentence is wrong).

```declaration turn=1b.10a
module: emailextract/evals/l1.py
module: emailextract/evals/labels.py
module: emailextract/msgcontainer.py
module: fixtures/msg/msg_v4_sectors.expected.json
module: tests/ledger/facts_ledger.json
module: tests/ledger/label_ledger.json
module: tests/test_labels.py
module: tests/test_facts_coverage.py
module: tests/test_facts_ledger.py
module: tests/test_l1_gate.py
module: tests/test_msg_measurers.py
module: tests/test_turn_declarations.py
module: docs/design/phase1b-ledgers.md
module: docs/design/phase1-turn-declarations.md
module: docs/design/phase1b-facts.md
test: tests/test_msg_measurers.py::test_measurer_msg_container_layout
test: tests/test_msg_measurers.py::test_measurer_msg_sector_accounting
test: tests/test_msg_measurers.py::test_measurer_msg_message_class
test: tests/test_msg_measurers.py::test_measurer_msg_body_streams
test: tests/test_msg_measurers.py::test_measurer_msg_recipients
test: tests/test_msg_measurers.py::test_measurer_msg_time_facts
test: tests/test_msg_measurers.py::test_measurer_msg_codepage_ladder
test: tests/test_msg_measurers.py::test_measurer_msg_stream_faults
test: tests/test_msg_measurers.py::test_measurer_msg_attachments
test: tests/test_msg_measurers.py::test_measurer_msg_embedded_summary
test: tests/test_msg_measurers.py::test_measurer_msg_storage_tree_sha256
test: tests/test_msg_measurers.py::test_every_msg_sidecar_loads_and_names_only_declared_facts
test: tests/test_msg_measurers.py::test_every_msg_fixture_has_a_sidecar_or_a_recorded_exemption
test: tests/test_msg_measurers.py::test_the_eml_measurement_is_unchanged_by_the_container_handle
test: tests/test_msg_measurers.py::test_msg_gaps_ride_the_existing_gaps_later_channel
test: tests/test_msg_measurers.py::test_the_facts_ledger_pins_the_eleven_ids
test: tests/test_msg_measurers.py::test_the_measured_values_are_deterministic_under_two_hash_seeds
test: tests/test_msg_measurers.py::test_hostile_and_fuzzed_bytes_never_raise_out_of_a_measurer
test: tests/test_facts_coverage.py::test_every_phase1b_fact_meets_its_floor
test: tests/test_facts_coverage.py::test_a_fact_below_its_floor_fails
stop: after the eleven msg.* measurers, the .msg sidecars and the coverage floors; 1b.10b is the gates
```

```declaration turn=1b.10b
module: emailextract/versions.py
module: emailextract/__init__.py
module: tools/behavior_ledger.py
module: tools/update_behavior_ledger.py
module: tests/ledger/behavior_ledger.json
module: tests/ledger/corpus.json
module: tests/test_behavior_ledger.py
module: tests/test_phase1_scope.py
module: tests/test_turn_declarations.py
module: tests/test_phase1b_gap_gate.py
module: tests/test_phase1b_hostile_run.py
module: tests/test_phase1b_scope.py
module: tests/test_phase1b_report.py
module: docs/phase1b-report.md
module: docs/design/phase1b-ledgers.md
module: docs/design/phase1-turn-declarations.md
module: CHANGELOG.md
module: README.md
module: pyproject.toml
test: tests/test_behavior_ledger.py::test_the_msg_components_are_keyed_by_their_own_constants
test: tests/test_behavior_ledger.py::test_the_msg_corpus_is_a_second_list_and_moves_no_eml_line
test: tests/test_behavior_ledger.py::test_the_hostile_msg_stems_match_the_fixture_builder
test: tests/test_behavior_ledger.py::test_a_cfb_classification_change_moves_the_cfb_fingerprint
test: tests/test_behavior_ledger.py::test_a_msg_reader_value_change_moves_the_msg_reader_fingerprint
test: tests/test_behavior_ledger.py::test_a_projection_byte_change_moves_the_msg_projection_fingerprint
test: tests/test_behavior_ledger.py::test_the_msg_fingerprints_do_not_move_with_the_recorded_environment
test: tests/test_turn_declarations.py::test_every_phase1b_declared_test_is_collected
test: tests/test_turn_declarations.py::test_every_undeclared_phase1b_test_fails_the_declaration
test: tests/test_phase1b_gap_gate.py::test_every_msg_gap_id_has_a_mutation_case
test: tests/test_phase1b_gap_gate.py::test_the_msg_ids_are_read_off_live_gap_ids
test: tests/test_phase1b_gap_gate.py::test_the_phase1b_gap_gate_fails_when_a_gap_is_dropped
test: tests/test_phase1b_hostile_run.py::test_every_hostile_msg_input_yields_a_document_or_a_named_refusal
test: tests/test_phase1b_hostile_run.py::test_the_hostile_inventory_is_stable_across_hash_seeds
test: tests/test_phase1b_scope.py::test_the_library_imports_with_no_olefile_and_no_gpl
test: tests/test_phase1b_scope.py::test_no_real_msg_is_in_the_repository
test: tests/test_phase1b_scope.py::test_fixtures_real_is_empty
test: tests/test_phase1b_report.py::test_the_phase1b_report_sections_are_present_and_non_empty
test: tests/test_phase1b_report.py::test_the_phase1b_report_names_the_version_bumps_and_the_licences
test: tests/test_phase1b_report.py::test_the_phase1b_report_records_the_max_input_bytes_asymmetry
stop: after the phase1b gap gate, the hostile run, the scope test, the three ledger components, the report and the 0.2.0 edits; the owner commits and tags v0.2.0
```

```declaration turn=1b.10c
module: emailextract/ingest.py
module: tests/test_ingest_msg.py
module: tests/test_phase1b_hostile_run.py
module: tests/test_turn_declarations.py
module: docs/phase1b-report.md
module: docs/design/phase1b-ledgers.md
module: docs/design/phase1-turn-declarations.md
module: CHANGELOG.md
test: tests/test_ingest_msg.py::test_ingest_path_ingests_every_committed_msg
test: tests/test_ingest_msg.py::test_re_ingesting_a_msg_directory_is_a_no_op
test: tests/test_ingest_msg.py::test_an_oversized_msg_is_skipped_before_a_container_is_built
test: tests/test_ingest_msg.py::test_a_mixed_eml_and_msg_directory_ingests_both
test: tests/test_ingest_msg.py::test_the_msg_manifest_is_byte_identical_across_seeds_and_interpreters
test: tests/test_ingest_msg.py::test_a_hostile_msg_directory_yields_documents_or_named_skips
stop: `ingest_path` ingests every committed `.msg`, the hostile run goes through the entry point, the report and CHANGELOG say the finding was fixed, and nothing is committed or tagged
```

```declaration turn=BODY1
module: emailextract/bodytext.py
module: emailextract/assemble.py
module: emailextract/versions.py
module: emailextract/__init__.py
module: tools/behavior_ledger.py
module: tests/ledger/behavior_ledger.json
module: tests/support/body_text_labels.py
module: tests/test_body_text.py
module: tests/test_attach_payloads.py
module: tests/test_phase1_scope.py
module: tests/test_phase0_gaps.py
module: tests/test_versions.py
module: tests/test_turn_declarations.py
module: docs/design/phase1-turn-declarations.md
module: docs/design/turn-BODY1-note.md
test: tests/test_body_text.py::test_each_labelled_fixture_returns_its_typed_text
test: tests/test_body_text.py::test_every_labelled_fixture_takes_the_view_d14_digests
test: tests/test_body_text.py::test_the_segments_partition_the_text_and_every_locator_resolves
test: tests/test_body_text.py::test_a_message_with_no_text_body_has_a_reason_not_an_exception
test: tests/test_body_text.py::test_a_source_that_is_not_a_message_is_a_typed_refusal
test: tests/test_body_text.py::test_a_body_that_cannot_be_decoded_is_a_typed_refusal
test: tests/test_body_text.py::test_max_chars_boundaries_truncate_and_flag
test: tests/test_body_text.py::test_max_chars_outside_its_bounds_is_a_caller_error
test: tests/test_body_text.py::test_the_msg_and_eml_of_one_message_agree_on_text
test: tests/test_body_text.py::test_a_zero_width_space_survives_and_a_tracking_pixel_adds_no_text
test: tests/test_body_text.py::test_the_record_stamps_every_version
test: tests/test_body_text.py::test_the_body_accessor_is_exported_from_the_package
test: tests/test_body_text.py::test_no_manifest_byte_changes
test: tests/test_body_text.py::test_the_accessor_stores_nothing_and_a_second_call_re_reads
test: tests/test_body_text.py::test_a_decode_change_moves_the_body_text_fingerprint
test: tests/test_body_text.py::test_the_two_accessor_components_are_keyed_by_their_own_constants
test: tests/test_body_text.py::test_the_accessor_imports_no_network_and_no_new_dependency
test: tests/test_body_text.py::test_an_unknown_source_kind_is_refused_by_type
test: tests/test_attach_payloads.py::test_each_labelled_fixture_returns_its_typed_payloads
test: tests/test_attach_payloads.py::test_the_payload_matches_the_occurrence_the_manifest_carries
test: tests/test_attach_payloads.py::test_every_occurrence_of_every_committed_message_yields_one_result
test: tests/test_attach_payloads.py::test_the_count_ceiling_refuses_the_rest_and_names_the_reason
test: tests/test_attach_payloads.py::test_an_attachment_larger_than_the_ceiling_is_refused_not_returned
test: tests/test_attach_payloads.py::test_the_total_ceiling_stops_the_iteration_within_the_budget
test: tests/test_attach_payloads.py::test_a_fifty_attachment_message_stays_within_the_ceiling
test: tests/test_attach_payloads.py::test_a_large_base64_blob_is_refused_without_returning_its_bytes
test: tests/test_attach_payloads.py::test_an_oversized_message_is_refused_by_the_entry_point_before_any_decode
test: tests/test_attach_payloads.py::test_a_nested_message_is_returned_unrecursed
test: tests/test_attach_payloads.py::test_a_decorative_occurrence_is_skipped_and_reported
test: tests/test_attach_payloads.py::test_a_source_that_is_not_a_message_yields_one_refusal
test: tests/test_attach_payloads.py::test_a_message_with_no_attachment_yields_nothing
test: tests/test_attach_payloads.py::test_the_bounds_are_validated
test: tests/test_attach_payloads.py::test_the_defaults_are_documented_numbers
test: tests/test_attach_payloads.py::test_no_attachment_byte_reaches_a_record
stop: after the two accessors, the typed labels, the two ledger components, the mutation table and the note; nothing is committed and nothing is released
```

```declaration turn=BODY1-attachment-bytes
module: emailextract/bodytext.py
module: emailextract/walk.py
module: tests/golden/eml_golden.json
module: tests/ledger/label_ledger.json
module: emailextract/walk.py
module: emailextract/msgcontainer.py
module: emailextract/versions.py
module: tools/behavior_ledger.py
module: tests/ledger/behavior_ledger.json
module: tests/test_attach_payloads.py
module: tests/test_body_text.py
module: tests/test_behavior_ledger.py
module: tests/test_phase1b_report.py
module: tests/test_turn_declarations.py
module: docs/design/phase1-turn-declarations.md
module: CHANGELOG.md
test: tests/test_attach_payloads.py::test_a_msg_attachment_stored_other_than_by_value_is_refused_not_returned_empty
test: tests/test_attach_payloads.py::test_a_by_value_msg_attachment_is_still_returned
test: tests/test_attach_payloads.py::test_a_refused_method_does_not_spend_the_count_or_byte_budget
test: tests/test_attach_payloads.py::test_an_unreadable_msg_stream_is_extractor_error_with_the_fault_not_size_cap
test: tests/test_attach_payloads.py::test_a_payload_whose_transfer_decode_fell_back_is_refused_decode_failed
test: tests/test_attach_payloads.py::test_the_msg_half_of_the_accessor_is_pinned_by_its_own_ledger_component
test: tests/test_attach_payloads.py::test_a_text_attachment_with_a_wrong_charset_is_returned_with_its_exact_bytes
test: tests/test_attach_payloads.py::test_a_text_msg_attachment_with_undecodable_charset_bytes_is_returned
test: tests/test_attach_payloads.py::test_a_msg_attachment_with_no_attach_method_is_refused_not_returned_empty
test: tests/test_attach_payloads.py::test_missing_padding_base64_and_quoted_printable_damage_are_unchanged
test: tests/test_attach_payloads.py::test_a_by_value_msg_attachment_tagged_multipart_is_one_leaf
test: tests/test_attach_payloads.py::test_control_characters_in_a_msg_mime_tag_or_content_id_inject_nothing
test: tests/test_attach_payloads.py::test_a_misspelt_or_empty_identity_encoding_is_returned_unchanged
test: tests/test_attach_payloads.py::test_other_unknown_encodings_are_still_refused
test: tests/test_attach_payloads.py::test_x_base64_is_decoded_as_base64
test: tests/test_input_robustness.py::test_a_surrogate_charset_does_not_stop_a_directory_ingest
test: tests/test_input_robustness.py::test_one_file_that_cannot_be_stored_is_a_row_not_the_end_of_the_run
test: tests/test_input_robustness.py::test_utf7_surrogate_body_text_is_encodable_and_keeps_the_bytes
test: tests/test_input_robustness.py::test_ordinary_utf7_still_decodes
test: tests/test_input_robustness.py::test_overlapping_quote_boundaries_are_capped_and_the_cap_is_recorded
test: tests/test_input_robustness.py::test_the_boundary_budget_is_one_per_message_not_per_part
test: tests/test_input_robustness.py::test_a_huge_continuation_index_allocates_nothing_like_it
test: tests/test_input_robustness.py::test_deep_or_long_html_is_never_cut_from_the_text
test: tests/test_input_robustness.py::test_the_html_element_cap_keeps_the_text_and_is_recorded
test: tests/test_input_robustness.py::test_deep_html_quote_container_is_still_a_boundary
test: tests/test_input_robustness.py::test_line_scanning_is_linear_with_one_kind_of_terminator
test: tests/test_input_robustness.py::test_streams_sharing_sectors_are_faulted_not_copied
test: tests/test_input_robustness.py::test_the_root_mini_stream_is_built_once
test: tests/test_input_robustness.py::test_attachments_past_the_cap_are_recorded
test: tests/test_input_robustness.py::test_a_codec_that_is_not_a_mail_charset_is_not_run
test: tests/test_input_robustness.py::test_an_odd_filename_does_not_fail_the_document
test: tests/test_input_robustness.py::test_unterminated_transport_headers_keep_the_body
test: tests/test_input_robustness.py::test_a_failing_attachment_does_not_fail_the_message_or_its_neighbours
test: tests/test_input_robustness.py::test_a_name_a_row_cannot_hold_is_skipped_and_the_run_goes_on
test: tests/test_input_robustness.py::test_a_name_that_is_not_utf8_is_skipped_and_the_run_goes_on
test: tests/test_input_robustness.py::test_a_fifo_is_skipped_and_never_opened_for_reading
test: tests/test_input_robustness.py::test_a_link_to_a_device_is_skipped
test: tests/test_input_robustness.py::test_a_file_longer_than_its_stated_size_is_read_only_to_the_cap
test: tests/test_input_robustness.py::test_a_symlink_loop_is_a_row_not_the_end_of_the_run
test: tests/test_input_robustness.py::test_a_multipart_of_empty_lines_does_not_cost_hundreds_of_times_its_size
test: tests/test_input_robustness.py::test_the_line_table_reads_like_the_lines_it_replaced
test: tests/test_input_robustness.py::test_body_text_is_encodable_whatever_the_projection_returns
test: tests/test_input_robustness.py::test_safe_filename_gives_a_basename_or_nothing
test: tests/test_input_robustness.py::test_safe_filename_fits_a_file_system
test: tests/test_input_robustness.py::test_a_refusal_does_not_repeat_a_long_transfer_encoding
test: tests/test_input_robustness.py::test_a_bad_manifest_path_is_not_repeated_in_the_error
test: tests/test_input_robustness.py::test_a_missing_path_is_not_repeated_in_the_error
test: tests/test_input_robustness.py::test_choosing_a_msg_boundary_is_linear_in_the_body
test: tests/test_input_robustness.py::test_the_msg_boundary_is_the_one_the_old_search_chose
test: tests/test_input_robustness.py::test_a_message_of_boundary_lines_is_memory_bounded_and_the_fold_is_recorded
test: tests/test_input_robustness.py::test_parts_are_listed_one_by_one_until_too_many_are_unread
test: tests/test_input_robustness.py::test_parts_too_deep_to_read_fold_as_a_depth_cap
test: tests/test_input_robustness.py::test_delimiter_lines_after_the_close_are_not_held
test: tests/test_input_robustness.py::test_an_over_cap_header_region_is_not_parsed_into_fields
stop: the three "do first" refusals of `docs/design/attachment-bytes.md` (4.3, the refuse form of 4.1, 4.4) with `ATTACHMENT_ACCESSOR_VERSION` "2" and its ledger lines, plus the review fixes (a charset fallback is not a refusal, a missing attach method is refused; a `.msg` by-value attachment is always one leaf, control characters are kept out of its synthetic headers, identity CTE spellings are returned) with `MSG_PROJECTION_VERSION` "2"; no new reason id, no record shape, no label or sidecar edited; nothing is committed or released; later, the input-robustness fixes added `tests/test_input_robustness.py` (`docs/input-robustness-fixes.md`)
```

```declaration turn=BODY-views
module: emailextract/htmlspaced.py
module: emailextract/bodytext.py
module: emailextract/assemble.py
module: emailextract/versions.py
module: emailextract/__init__.py
module: tools/behavior_ledger.py
module: tests/ledger/behavior_ledger.json
module: tests/test_body_views.py
module: tests/test_phase1_scope.py
module: tests/test_versions.py
module: tests/test_turn_declarations.py
module: docs/design/phase1-turn-declarations.md
test: tests/test_body_views.py::test_a_boundary_element_separates_words
test: tests/test_body_views.py::test_an_inline_element_never_splits_a_word
test: tests/test_body_views.py::test_without_the_breaks_it_is_the_frozen_projection
test: tests/test_body_views.py::test_every_view_is_returned_and_body_text_is_unchanged
test: tests/test_body_views.py::test_the_line_table_indexes_the_view_it_came_with
test: tests/test_body_views.py::test_second_body_parts_and_calendar_parts_are_views_too
test: tests/test_body_views.py::test_max_chars_cuts_each_view_and_says_so
test: tests/test_body_views.py::test_no_body_view_and_a_refusal
test: tests/test_body_views.py::test_a_part_the_walker_skipped_is_named_and_an_empty_one_is_not
test: tests/test_body_views.py::test_parts_past_the_part_limit_are_named
test: tests/test_body_views.py::test_a_tag_a_browser_ignores_never_splits_a_word
test: tests/test_body_views.py::test_a_boundary_a_browser_shows_still_separates_words
stop: after the every-view accessor, its ledger component and its tests; nothing is released; later, the merges-review fix for ignored tags moved `BODY_VIEWS_VERSION` to "2" with its ledger lines
```
