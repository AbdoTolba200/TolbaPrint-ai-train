// EXPERIMENT C3, side track. NOT merged, NOT compiled (no Kotlin compiler was available when this was written).
// I could not see the app repo, so this is a standalone file to be adapted to the real TaskCodec / PresetGate types by whoever owns the device side.
// Wire format must match scripts/common.py with TOLBA_FORMAT=compact; vectors in device/compact_vectors.json.
package tolba.print.ai

object TaskCodecCompact {
    const val SYSTEM = "Set printer options. Reply with one line."
    val KEYS = listOf("paperSize", "colorMode", "duplexMode", "quality", "paperSource", "copies")

    /** "current: A4|COLOR|SIMPLEX|NORMAL|AUTO|1\nrequest: <text with whitespace collapsed>" */
    fun userMessage(text: String, current: Map<String, String>): String =
        "current: " + KEYS.joinToString("|") { current.getValue(it) } + "\nrequest: " + text.trim().split(Regex("\\s+")).joinToString(" ")

    /** Model line -> map of the six settings, or null (caller treats null as "no change", same as an invalid JSON answer). Enum validation stays in PresetGate. */
    fun parse(raw: String): Map<String, String>? {
        val line = raw.replace("<|ifm|im_end|>", "").trim().lineSequence().firstOrNull()?.trim() ?: return null
        val p = line.split("|")
        if (p.size != KEYS.size || p.last().trim().toIntOrNull() == null) return null
        return KEYS.zip(p.map { it.trim() }).toMap()
    }
}
