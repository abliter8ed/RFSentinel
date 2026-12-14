package com.rfsentinel.app.ui

import android.graphics.Typeface
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.View
import android.widget.AdapterView
import android.widget.ArrayAdapter
import android.widget.LinearLayout
import android.widget.RadioButton
import android.widget.RadioGroup
import android.widget.ScrollView
import android.widget.Spinner
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity
import com.google.android.material.button.MaterialButton
import com.rfsentinel.app.service.ArrayReadings
import com.rfsentinel.app.util.Prefs
import com.rfsentinel.app.util.applySystemBarInsets
import kotlin.math.abs

/**
 * Setting up Locate's antenna array: which antennas it has (ESP32 boards each on its own directional antenna, the
 * USB WiFi adapter's antennas), which way each points, how wide their beams are, which way the array's front faces,
 * and its calibration (one slow turn). Each antenna shows live what it hears, and a board can blink its LED so you
 * can tell which is which (a board without one: a phone held against its antenna makes its row the loudest).
 * Calibration also catches an antenna that hears far less than the rest (a connector that doesn't mate). Saves as it
 * goes.
 */
class ArraySetupActivity : AppCompatActivity() {

    private val main = Handler(Looper.getMainLooper())
    private val dp by lazy { resources.displayMetrics.density }
    private lateinit var antennaBox: LinearLayout
    private lateinit var emptyText: TextView
    private lateinit var calText: TextView
    private lateinit var calButton: MaterialButton
    private lateinit var resetButton: MaterialButton
    private val rows = LinkedHashMap<String, Row>()
    private var compass: Compass? = null
    private var calStart = 0L
    /** While calibrating: which 10° slices of the turn the array has faced (with the phone fixed to it). */
    private val turned = BooleanArray(36)

    private inner class Row(val key: String) {
        val view = LinearLayout(this@ArraySetupActivity).apply {
            orientation = LinearLayout.VERTICAL
            background = VisualMode.card(context)
            val p = (12 * dp).toInt(); setPadding(p, p, p, p)
        }
        val name = TextView(this@ArraySetupActivity).apply { textSize = 15f; setTypeface(typeface, Typeface.BOLD) }
        val status = TextView(this@ArraySetupActivity).apply { textSize = 13f; alpha = 0.8f }
        val where = Spinner(this@ArraySetupActivity)
        val blink = MaterialButton(this@ArraySetupActivity, null, com.google.android.material.R.attr.materialButtonOutlinedStyle).apply {
            text = "Blink"; setOnClickListener { ArrayReadings.blink(key.removePrefix(ArrayReadings.ESP)) }
        }
        init {
            name.text = label(key)
            where.adapter = ArrayAdapter(this@ArraySetupActivity, android.R.layout.simple_spinner_dropdown_item, POSITIONS)
            where.setSelection(positionOf(key))
            where.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
                override fun onItemSelected(p: AdapterView<*>?, v: View?, pos: Int, id: Long) { save() }
                override fun onNothingSelected(p: AdapterView<*>?) {}
            }
            view.addView(name)
            view.addView(status)
            view.addView(LinearLayout(this@ArraySetupActivity).apply {
                orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL
                addView(TextView(context).apply { text = "Points"; textSize = 14f }, LinearLayout.LayoutParams(-2, -2).apply { marginEnd = (8 * dp).toInt() })
                addView(where, LinearLayout.LayoutParams(0, -2, 1f))
                if (key.startsWith(ArrayReadings.ESP)) addView(blink)
            })
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        title = "Antenna array"
        supportActionBar?.setDisplayHomeAsUpEnabled(true)
        val col = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            val p = (16 * dp).toInt(); setPadding(p, p, p, p)
        }
        col.addView(text("Directional antennas fixed pointing different ways, back to back around one post: Locate shows " +
            "the device's direction at once, without turning. Each antenna is an ESP32 board on its own antenna (the RFS-DF " +
            "sector firmware; other ESP32 firmware works roughly) or one antenna of the USB WiFi adapter. Eight pointing " +
            "every 45° is best; six (every 60°) or four (front, right, back, left) cover all round too.", 14f))

        col.addView(header("Antennas"))
        col.addView(text("Which board is which: Blink flashes a board's LED (XIAO ESP32-S3; the XIAO ESP32-C3 has none). " +
            "Or hold a phone with WiFi on against one antenna: that board's row says loudest.", 13f).apply { alpha = 0.8f })
        emptyText = text("Nothing heard yet: start the scan with the boards (or the adapter) plugged in.", 14f)
        col.addView(emptyText)
        antennaBox = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        col.addView(antennaBox)

        col.addView(header("Antenna type"))
        col.addView(choices(Prefs.ArrayBeam.entries.map { it.label }, Prefs.arrayBeam(this).ordinal) {
            Prefs.setArrayBeam(this, Prefs.ArrayBeam.entries[it])
        })

        col.addView(header("Amplifier"))
        col.addView(text("An LNA between each antenna and its board hears farther. Readings then come in that much " +
            "stronger: the app takes it back off for distances, and the direction finder allows for it.", 13f).apply { alpha = 0.8f })
        col.addView(choices(Prefs.ArrayAmp.entries.map { it.label }, Prefs.arrayAmp(this).ordinal) {
            val amp = Prefs.ArrayAmp.entries[it]
            Prefs.setArrayAmp(this, amp)
            ArrayReadings.ampDb = amp.gainDb
        })

        col.addView(header("Which way the array's front faces"))
        col.addView(choices(Prefs.ArrayFront.entries.map { it.label }, Prefs.arrayFront(this).ordinal) {
            Prefs.setArrayFront(this, Prefs.ArrayFront.entries[it])
        })

        col.addView(header("Calibration"))
        calText = text("", 14f)
        col.addView(calText)
        calButton = MaterialButton(this).apply { setOnClickListener { if (ArrayReadings.calibrating) finishCalibration() else startCalibration() } }
        resetButton = MaterialButton(this, null, com.google.android.material.R.attr.materialButtonOutlinedStyle).apply {
            text = "Reset"; setOnClickListener { Prefs.setArrayOffsets(this@ArraySetupActivity, emptyMap()); showCalibration(null) }
        }
        col.addView(LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            addView(calButton); addView(resetButton)
        })
        showCalibration(null)

        val scroll = ScrollView(this).apply { addView(col) }
        setContentView(scroll)
        scroll.applySystemBarInsets()
    }

    override fun onResume() {
        super.onResume()
        compass = Compass(this).also { it.start() }
        main.post(refresh)
    }

    override fun onPause() {
        main.removeCallbacks(refresh)
        compass?.stop(); compass = null
        if (ArrayReadings.calibrating) { ArrayReadings.cancelCalibration(); showCalibration("Calibration stopped: the screen was left.") }
        super.onPause()
    }

    override fun onSupportNavigateUp(): Boolean { finish(); return true }

    private val refresh = object : Runnable {
        override fun run() {
            val now = System.currentTimeMillis()
            val live = ArrayReadings.live(now).associateBy { it.key }
            // The antennas placed, then any other heard lately.
            val keys = (Prefs.arrayAntennas(this@ArraySetupActivity).map { it.first } + live.keys).distinct()
            for (k in keys) if (k !in rows) Row(k).also { rows[k] = it; antennaBox.addView(it.view, LinearLayout.LayoutParams(-1, -2).apply { topMargin = (8 * dp).toInt() }) }
            emptyText.visibility = if (rows.isEmpty()) View.VISIBLE else View.GONE
            // The one hearing something far louder than the rest (a phone held against its antenna).
            val loud = live.values.filter { now - it.lastHeard <= ArrayReadings.ALIVE_MS && it.strongest != null }
                .sortedByDescending { it.strongest!! }
            val loudest = loud.getOrNull(0)?.takeIf { a -> loud.getOrNull(1)?.let { a.strongest!! - it.strongest!! >= LOUDEST_DB } == true }?.key
            for ((k, r) in rows) {
                val l = live[k]
                r.status.text = when {
                    l == null -> "Not heard lately"
                    now - l.lastHeard > ArrayReadings.ALIVE_MS -> "Quiet for ${(now - l.lastHeard) / 1000} s"
                    else -> listOfNotNull(if (k == loudest) "◀ LOUDEST" else null, l.strongest?.let { "strongest $it dBm" },
                        "${l.perSecond} readings a second").joinToString(" · ")
                }
            }
            if (ArrayReadings.calibrating) {
                compass?.degrees?.let { turned[(HeadingFusion.norm(it) / 10f).toInt() % 36] = true }
                val keys2 = placed().map { it.first }
                val (devices, usable) = ArrayReadings.calibrationProgress(keys2)
                val secs = (now - calStart) / 1000
                calText.text = "Turn the array round once, slowly, about a minute for the whole turn. Keep it level.\n\n" +
                    "$secs s · $devices devices heard · $usable heard by every antenna" +
                    (if (Prefs.arrayFront(this@ArraySetupActivity) == Prefs.ArrayFront.PHONE && compass?.degrees != null)
                        " · turned ${turned.count { it } * 10}° of 360°" else "")
                calButton.isEnabled = now - calStart >= MIN_CAL_MS
            }
            main.postDelayed(this, REFRESH_MS)
        }
    }

    /** The antennas given a position, in the order they point (from the front, clockwise). */
    private fun placed(): List<Pair<String, Float>> = rows.values.mapNotNull { r ->
        r.where.selectedItemPosition.takeIf { it > 0 }?.let { r.key to (it - 1) * STEP_DEG }
    }.sortedBy { it.second }

    private fun save() {
        if (rows.isEmpty()) return
        // Antennas that aren't showing (not heard and never placed) keep their place.
        val shown = rows.keys
        val kept = Prefs.arrayAntennas(this).filter { it.first !in shown }
        Prefs.setArrayAntennas(this, (kept + placed()).sortedBy { it.second })
    }

    private fun positionOf(key: String): Int =
        Prefs.arrayAntennas(this).firstOrNull { it.first == key }?.let { (Math.round(it.second / STEP_DEG) % STEPS) + 1 } ?: 0

    private fun startCalibration() {
        if (placed().size < 2) { calText.text = "Place at least two antennas first (Points)."; return }
        turned.fill(false)
        calStart = System.currentTimeMillis()
        ArrayReadings.startCalibration()
        calButton.text = "Finish"
        calButton.isEnabled = false
        resetButton.visibility = View.GONE
    }

    private fun finishCalibration() {
        val keys = placed().map { it.first }
        val offsets = ArrayReadings.finishCalibration(keys)
        if (offsets == null) {
            showCalibration("Too little heard by every antenna. Try where more WiFi and Bluetooth devices are around, and turn more slowly.")
            return
        }
        Prefs.setArrayOffsets(this, keys.zip(offsets.toList()).toMap())
        showCalibration("Calibrated.")
    }

    private fun showCalibration(note: String?) {
        val offsets = Prefs.arrayOffsets(this)
        val antennas = Prefs.arrayAntennas(this)
        calButton.text = "Calibrate"
        calButton.isEnabled = true
        resetButton.visibility = if (offsets.isEmpty()) View.GONE else View.VISIBLE
        calText.text = listOfNotNull(note,
            if (offsets.isEmpty()) "Not calibrated: antennas and boards differ by a few dB, which bends the direction. Calibrate: " +
                "start, then turn the array round once, slowly, where WiFi and Bluetooth devices are around (a street, a car park)."
            else "Each antenna's correction: " + antennas.joinToString(", ") { (k, az) ->
                "${ArrayLocate.position(az)} ${offsets[k]?.let { "%+.1f dB".format(it) } ?: "none"}"
            },
            suspects(antennas, offsets)
        ).joinToString("\n\n")
    }

    /** Antennas the calibration found far off the rest: usually a connector, not the antenna. */
    private fun suspects(antennas: List<Pair<String, Float>>, offsets: Map<String, Float>): String? {
        val off = antennas.mapNotNull { (k, az) -> offsets[k]?.takeIf { abs(it) >= SUSPECT_DB }?.let { az to it } }
        if (off.isEmpty()) return null
        return off.joinToString("\n") { (az, v) ->
            if (v > 0) "⚠ The ${ArrayLocate.position(az).lowercase()} antenna hears ${"%.0f".format(v)} dB less than the rest. " +
                "Check its connectors: the antenna's SMA socket needs a pigtail with a center pin (an RP-SMA one doesn't " +
                "mate), the U.FL plug clicked fully onto the board, no kinked cable, nothing metal right by it."
            else "⚠ The ${ArrayLocate.position(az).lowercase()} antenna hears ${"%.0f".format(-v)} dB more than the rest: " +
                "a different antenna model, or something reflecting right next to it."
        }
    }

    private fun header(s: String) = TextView(this).apply {
        text = s.uppercase(); textSize = 12f; setTypeface(typeface, Typeface.BOLD); letterSpacing = 0.08f
        setTextColor(ChipStyle.accent(context).first)
        setPadding(0, (20 * dp).toInt(), 0, (4 * dp).toInt())
    }

    private fun text(s: String, sp: Float) = TextView(this).apply { text = s; textSize = sp; setPadding(0, (4 * dp).toInt(), 0, (4 * dp).toInt()) }

    private fun choices(names: List<String>, checked: Int, onPick: (Int) -> Unit) = RadioGroup(this).also { g ->
        names.forEachIndexed { i, n -> g.addView(RadioButton(this).apply { id = View.generateViewId(); text = n; isChecked = i == checked }) }
        g.setOnCheckedChangeListener { gr, id -> gr.indexOfChild(gr.findViewById(id)).takeIf { it >= 0 }?.let(onPick) }
    }

    companion object {
        private const val REFRESH_MS = 500L
        /** A turn takes a while: Finish waits this long. */
        private const val MIN_CAL_MS = 20_000L
        /** Where an antenna can point: every 15°, so 3, 4, 6, 8, 12 or 24 antennas sit evenly. */
        private const val STEP_DEG = 15f
        private const val STEPS = 24
        private val POSITIONS = listOf("Not used") + (0 until STEPS).map { ArrayLocate.position(it * STEP_DEG) }
        /** A row is the loudest when it hears this much more than the next. */
        private const val LOUDEST_DB = 8
        /** A calibration correction this big means something's wrong with that antenna. */
        private const val SUSPECT_DB = 6f

        /** "ESP32 board …A1B2C3" or "USB WiFi adapter, antenna B". */
        fun label(key: String): String = when {
            key.startsWith(ArrayReadings.CHAIN) -> "USB WiFi adapter, antenna ${key.removePrefix(ArrayReadings.CHAIN)}"
            key.startsWith(ArrayReadings.ESP) -> "ESP32 board …${key.removePrefix(ArrayReadings.ESP).takeLast(6)}"
            else -> key
        }
    }
}
