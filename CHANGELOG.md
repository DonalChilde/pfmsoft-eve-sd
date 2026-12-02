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

- Metadata and report validation now use msgspec. Invalid data raises
  `msgspec.ValidationError` (a `ValueError`) instead of Pydantic's validation
  error; settings continue to use pydantic-settings.
- SDE dataset and archive metadata YAML decoding now use msgspec. Invalid YAML
  raises `msgspec.DecodeError` instead of a PyYAML exception.

## 0.0.0 - 2025-11-09

### Whats Changed in 0.0.0

This is the start of something....

### Added

- Project Start

<https://keepachangelog.com/en/1.0.0/>

<!-- changelog-end -->
