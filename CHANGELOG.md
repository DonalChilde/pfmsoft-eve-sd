# Changelog
<!-- markdownlint-disable MD024 -->
<!-- changelog-begin -->

## [Unreleased](<https://github.com/DonalChilde/eve-sd/compare/0.0.0...dev>)
<!-- Dont forget to:
    - Update the Unreleased compare version to latest release tag
    - Update compare/_previous_version_tag_
    - Delete <a></a> tag
    - Update issues and pull requests as needed.-->
<!-- Copy paste release notes below here -->
<!-- scriv-insert-here -->

### Changed

- Database records now support JSON and MessagePack only. YAML imports default
  to MessagePack; YAML and pickle databases must be rebuilt from the source SDE.
- Metadata and report validation now use msgspec. Invalid data raises
  `msgspec.ValidationError` (a `ValueError`) instead of Pydantic's validation
  error; settings continue to use pydantic-settings.
- SDE dataset and archive metadata YAML decoding now use msgspec. Invalid YAML
  raises `msgspec.DecodeError` instead of a PyYAML exception.
- YAML-to-JSON export and the development fixture loader now use the same
  msgspec-based YAML file decoder.
- YAML browse and development fixture output use msgspec, warning on stderr
  when binary values, sets or tuples are converted to strings or lists.

## 0.0.0 - 2025-11-09

### Whats Changed in 0.0.0

This is the start of something....

### Added

- Project Start

<https://keepachangelog.com/en/1.0.0/>

<!-- changelog-end -->
