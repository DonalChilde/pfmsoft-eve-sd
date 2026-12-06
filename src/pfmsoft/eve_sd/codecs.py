"""Reusable msgspec JSON codecs shared across eve-sd modules.

msgspec recommends constructing encoders and decoders once and reusing them.
Codecs here are named for their role so that changing one purpose, such as CLI
presentation, cannot silently alter another, such as stored record bytes.
"""

import msgspec

RECORD_DECODER = msgspec.json.Decoder(dict[str, object])
"""Decodes one SDE record, requiring a JSON object.

Raises ``msgspec.ValidationError`` for valid JSON that is not an object and
``msgspec.DecodeError`` for malformed JSON.
"""

RECORD_ENCODER = msgspec.json.Encoder()
"""Encodes records to the compact form stored in the database.

Changing its options changes stored record bytes for newly imported content.
"""

METADATA_DECODER = msgspec.json.Decoder(dict[str, object])
"""Decodes a manifest, schema, or service response to a JSON object.

Typed validation of known metadata shapes is applied afterwards with
``msgspec.convert`` so the complete original object can be retained.
"""
