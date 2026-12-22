package com.pypocket.app

import android.annotation.SuppressLint
import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.Process
import android.text.Editable
import android.text.InputType
import android.text.Spannable
import android.text.SpannableString
import android.text.TextUtils
import android.text.TextWatcher
import android.text.style.ForegroundColorSpan
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.view.inputmethod.EditorInfo
import android.view.inputmethod.InputMethodManager
import android.webkit.JavascriptInterface
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.HorizontalScrollView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import org.json.JSONObject
import java.io.File

private const val MATCH = ViewGroup.LayoutParams.MATCH_PARENT
private val BG = Color.parseColor("#0E0E0E")
private val PANEL = Color.parseColor("#151515")
private val LINE = Color.parseColor("#2A2A2A")
private val FG = Color.parseColor("#E6E6E6")
private val DIM = Color.parseColor("#7A7A7A")
private val ACCENT = Color.parseColor("#5FD38D")
private val ERR = Color.parseColor("#FF6B6B")
private val C_KW = Color.parseColor("#FF7B72")
private val C_STR = Color.parseColor("#A5D6A7")
private val C_CMT = Color.parseColor("#6A737D")
private val C_NUM = Color.parseColor("#79C0FF")

private val RE_KW = Regex(
    "\\b(False|None|True|and|as|assert|async|await|break|class|continue|def|del|elif|else|except|" +
        "finally|for|from|global|if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|try|while|with|yield)\\b"
)
private val RE_NUM = Regex("\\b\\d+(\\.\\d+)?\\b")
private val RE_STR = Regex(
    "\"{3}[\\s\\S]*?\"{3}|'{3}[\\s\\S]*?'{3}|\"(\\\\.|[^\"\\\\\\n])*\"|'(\\\\.|[^'\\\\\\n])*'"
)
private val RE_CMT = Regex("#[^\\n]*")

class MainActivity : Activity() {
    private val ui = Handler(Looper.getMainLooper())
    private lateinit var host: PyHost
    private lateinit var scriptsDir: File
    private var currentFile: File? = null
    private var modified = false
    private var loading = false

    private lateinit var titleView: TextView
    private lateinit var runBtn: TextView
    private lateinit var stopBtn: TextView
    private lateinit var pages: FrameLayout
    private lateinit var editor: EditText
    private lateinit var consoleView: TextView
    private lateinit var consoleScroll: ScrollView
    private lateinit var inputEt: EditText
    private lateinit var promptView: TextView
    private lateinit var web: WebView
    private lateinit var filesBox: LinearLayout

    private val tabViews = ArrayList<TextView>()
    private val tabLines = ArrayList<View>()
    private val pageViews = ArrayList<View>()
    private var tab = 0
    private var replMore = false
    private var guiShown = false
    private var pageReady = false
    private val pendingJs = ArrayList<String>()
    private var lastStop = 0L

    private var busy = false
    private var nlPos = -1
    private val hl = Runnable { highlight() }

    private val outLock = Any()
    private val outBuf = ArrayList<Pair<String, Boolean>>()
    private var flushScheduled = false

    private fun dp(v: Int): Int = (v * resources.displayMetrics.density + 0.5f).toInt()

    // ------------------------------------------------------------------ жизненный цикл
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        scriptsDir = File(filesDir, "scripts")
        scriptsDir.mkdirs()
        installExamples()
        host = PyHost(this)

        val root = LinearLayout(this)
        root.orientation = LinearLayout.VERTICAL
        root.setBackgroundColor(BG)
        root.addView(buildTopBar())
        pages = FrameLayout(this)
        root.addView(pages, LinearLayout.LayoutParams(MATCH, 0, 1f))
        root.addView(buildTabs())
        setContentView(root)

        pageViews.add(buildEditor())
        pageViews.add(buildConsole())
        pageViews.add(buildWindow())
        pageViews.add(buildFiles())
        for (v in pageViews) pages.addView(v, FrameLayout.LayoutParams(MATCH, MATCH))

        showTab(0)
        val hello = File(scriptsDir, "hello.py")
        val first = if (hello.exists()) hello else scriptsDir.listFiles()?.firstOrNull { it.isFile }
        if (first != null) openFile(first) else updateTitle()
        updateButtons()
        updatePrompt()
        host.start()
    }

    override fun onPause() {
        super.onPause()
        saveCurrent()
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        if (tab != 0) showTab(0) else super.onBackPressed()
    }

    // ------------------------------------------------------------------ построение интерфейса
    private fun buildTopBar(): View {
        val bar = LinearLayout(this)
        bar.orientation = LinearLayout.HORIZONTAL
        bar.gravity = Gravity.CENTER_VERTICAL
        bar.setBackgroundColor(PANEL)
        titleView = TextView(this)
        titleView.setTextColor(FG)
        titleView.textSize = 14f
        titleView.typeface = Typeface.MONOSPACE
        titleView.setPadding(dp(14), 0, dp(8), 0)
        titleView.maxLines = 1
        titleView.ellipsize = TextUtils.TruncateAt.END
        titleView.gravity = Gravity.CENTER_VERTICAL
        bar.addView(titleView, LinearLayout.LayoutParams(0, dp(48), 1f))
        runBtn = actionButton("▶") { runCurrent() }
        stopBtn = actionButton("■") { stopPressed() }
        bar.addView(runBtn, LinearLayout.LayoutParams(dp(56), dp(48)))
        bar.addView(stopBtn, LinearLayout.LayoutParams(dp(56), dp(48)))
        return bar
    }

    private fun actionButton(label: String, onClick: () -> Unit): TextView {
        val t = TextView(this)
        t.text = label
        t.textSize = 20f
        t.gravity = Gravity.CENTER
        t.setTextColor(FG)
        t.setOnClickListener { onClick() }
        return t
    }

    private fun buildTabs(): View {
        val row = LinearLayout(this)
        row.orientation = LinearLayout.HORIZONTAL
        row.setBackgroundColor(PANEL)
        val names = listOf("КОД", "КОНСОЛЬ", "ОКНО", "ФАЙЛЫ")
        for ((i, n) in names.withIndex()) {
            val col = LinearLayout(this)
            col.orientation = LinearLayout.VERTICAL
            val line = View(this)
            col.addView(line, LinearLayout.LayoutParams(MATCH, dp(2)))
            val tv = TextView(this)
            tv.text = n
            tv.textSize = 11f
            tv.letterSpacing = 0.1f
            tv.gravity = Gravity.CENTER
            col.addView(tv, LinearLayout.LayoutParams(MATCH, dp(44)))
            col.setOnClickListener { showTab(i) }
            tabViews.add(tv)
            tabLines.add(line)
            row.addView(col, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        }
        return row
    }

    private fun showTab(i: Int) {
        tab = i
        for ((k, v) in pageViews.withIndex()) v.visibility = if (k == i) View.VISIBLE else View.GONE
        for (k in tabViews.indices) {
            tabViews[k].setTextColor(if (k == i) FG else DIM)
            tabLines[k].setBackgroundColor(if (k == i) ACCENT else PANEL)
        }
        if (i != 0) hideKeyboard()
        if (i == 3) refreshFiles()
    }

    private fun hideKeyboard() {
        val imm = getSystemService(INPUT_METHOD_SERVICE) as InputMethodManager
        val v = currentFocus ?: editor
        imm.hideSoftInputFromWindow(v.windowToken, 0)
    }

    private fun buildEditor(): View {
        val box = LinearLayout(this)
        box.orientation = LinearLayout.VERTICAL
        editor = EditText(this)
        editor.setBackgroundColor(BG)
        editor.setTextColor(FG)
        editor.typeface = Typeface.MONOSPACE
        editor.textSize = 14f
        editor.gravity = Gravity.TOP or Gravity.START
        editor.inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE or
            InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS or InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD
        editor.setPadding(dp(12), dp(8), dp(12), dp(8))
        editor.setHorizontallyScrolling(false)
        editor.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) {}

            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) {
                nlPos = if (!busy && before == 0 && count == 1 && s != null && s[start] == '\n') start else -1
            }

            override fun afterTextChanged(e: Editable?) {
                if (e == null || busy) return
                if (nlPos >= 0) autoIndent(e, nlPos)
                nlPos = -1
                if (!loading && !modified) {
                    modified = true
                    updateTitle()
                }
                scheduleHighlight()
            }
        })
        box.addView(editor, LinearLayout.LayoutParams(MATCH, 0, 1f))
        val sep = View(this)
        sep.setBackgroundColor(LINE)
        box.addView(sep, LinearLayout.LayoutParams(MATCH, dp(1)))
        box.addView(buildSymbols(), LinearLayout.LayoutParams(MATCH, dp(42)))
        return box
    }

    private fun buildSymbols(): View {
        val sv = HorizontalScrollView(this)
        sv.setBackgroundColor(PANEL)
        sv.isHorizontalScrollBarEnabled = false
        val row = LinearLayout(this)
        row.orientation = LinearLayout.HORIZONTAL
        val keys = listOf(
            "⇥" to "    ", "(" to "(", ")" to ")", "[" to "[", "]" to "]", "{" to "{", "}" to "}",
            ":" to ":", "=" to "=", "\"" to "\"", "'" to "'", "#" to "#", "_" to "_", "+" to "+",
            "-" to "-", "*" to "*", "/" to "/", "\\" to "\\", "<" to "<", ">" to ">", "!" to "!",
            "," to ",", "." to ".", "%" to "%", "&" to "&", "|" to "|", "~" to "~", "@" to "@"
        )
        for ((label, ins) in keys) {
            val t = TextView(this)
            t.text = label
            t.textSize = 17f
            t.typeface = Typeface.MONOSPACE
            t.setTextColor(FG)
            t.gravity = Gravity.CENTER
            t.setOnClickListener { insertText(ins) }
            row.addView(t, LinearLayout.LayoutParams(dp(40), dp(42)))
        }
        sv.addView(row)
        return sv
    }

    private fun insertText(s: String) {
        val a = minOf(editor.selectionStart, editor.selectionEnd).coerceAtLeast(0)
        val b = maxOf(editor.selectionStart, editor.selectionEnd).coerceAtLeast(0)
        editor.text.replace(a, b, s)
        editor.setSelection(a + s.length)
    }

    private fun buildConsole(): View {
        val box = LinearLayout(this)
        box.orientation = LinearLayout.VERTICAL
        consoleView = TextView(this)
        consoleView.typeface = Typeface.MONOSPACE
        consoleView.textSize = 13f
        consoleView.setTextColor(FG)
        consoleView.setPadding(dp(12), dp(8), dp(12), dp(8))
        consoleView.setTextIsSelectable(true)
        consoleScroll = ScrollView(this)
        consoleScroll.addView(consoleView)
        box.addView(consoleScroll, LinearLayout.LayoutParams(MATCH, 0, 1f))

        val sep = View(this)
        sep.setBackgroundColor(LINE)
        box.addView(sep, LinearLayout.LayoutParams(MATCH, dp(1)))

        val row = LinearLayout(this)
        row.orientation = LinearLayout.HORIZONTAL
        row.gravity = Gravity.CENTER_VERTICAL
        row.setBackgroundColor(PANEL)
        promptView = TextView(this)
        promptView.typeface = Typeface.MONOSPACE
        promptView.textSize = 14f
        promptView.setTextColor(ACCENT)
        promptView.setPadding(dp(12), 0, dp(4), 0)
        row.addView(promptView, LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, dp(48)))
        promptView.gravity = Gravity.CENTER_VERTICAL

        inputEt = EditText(this)
        inputEt.setBackgroundColor(Color.TRANSPARENT)
        inputEt.setTextColor(FG)
        inputEt.typeface = Typeface.MONOSPACE
        inputEt.textSize = 14f
        inputEt.inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS or
            InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD
        inputEt.imeOptions = EditorInfo.IME_ACTION_SEND
        inputEt.maxLines = 1
        inputEt.setOnEditorActionListener { _, _, _ ->
            submit()
            true
        }
        row.addView(inputEt, LinearLayout.LayoutParams(0, dp(48), 1f))

        val send = actionButton("⏎") { submit() }
        send.setTextColor(ACCENT)
        row.addView(send, LinearLayout.LayoutParams(dp(52), dp(48)))
        box.addView(row, LinearLayout.LayoutParams(MATCH, ViewGroup.LayoutParams.WRAP_CONTENT))
        return box
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun buildWindow(): View {
        web = WebView(this)
        web.setBackgroundColor(BG)
        web.settings.javaScriptEnabled = true
        web.addJavascriptInterface(JsBridge(), "Android")
        web.webViewClient = object : WebViewClient() {
            override fun onPageFinished(view: WebView?, url: String?) {
                pageReady = true
                for (j in pendingJs) web.evaluateJavascript(j, null)
                pendingJs.clear()
            }
        }
        web.loadUrl("file:///android_asset/gui.html")
        return web
    }

    inner class JsBridge {
        @JavascriptInterface
        fun ev(json: String) {
            host.guiEvent(json)
        }
    }

    private fun buildFiles(): View {
        val box = LinearLayout(this)
        box.orientation = LinearLayout.VERTICAL
        val add = TextView(this)
        add.text = "+ новый файл"
        add.setTextColor(ACCENT)
        add.textSize = 14f
        add.typeface = Typeface.MONOSPACE
        add.setPadding(dp(16), dp(14), dp(16), dp(14))
        add.setOnClickListener { newFileDialog() }
        box.addView(add)
        val sep = View(this)
        sep.setBackgroundColor(LINE)
        box.addView(sep, LinearLayout.LayoutParams(MATCH, dp(1)))
        filesBox = LinearLayout(this)
        filesBox.orientation = LinearLayout.VERTICAL
        val sv = ScrollView(this)
        sv.addView(filesBox)
        box.addView(sv, LinearLayout.LayoutParams(MATCH, 0, 1f))
        return box
    }

    // ------------------------------------------------------------------ файлы
    private fun installExamples() {
        if (!scriptsDir.list().isNullOrEmpty()) return
        try {
            val names = assets.list("examples") ?: return
            for (n in names) {
                assets.open("examples/$n").use { input ->
                    File(scriptsDir, n).outputStream().use { out -> input.copyTo(out) }
                }
            }
        } catch (e: Exception) {
            // примеры не обязательны
        }
    }

    private fun refreshFiles() {
        filesBox.removeAllViews()
        val list = scriptsDir.listFiles()?.filter { it.isFile }?.sortedBy { it.name.lowercase() } ?: emptyList()
        for (f in list) {
            val t = TextView(this)
            t.text = f.name
            t.textSize = 15f
            t.typeface = Typeface.MONOSPACE
            t.setTextColor(if (f == currentFile) ACCENT else FG)
            t.setPadding(dp(16), dp(14), dp(16), dp(14))
            t.setOnClickListener {
                saveCurrent()
                openFile(f)
                showTab(0)
            }
            t.setOnLongClickListener {
                fileMenu(f)
                true
            }
            filesBox.addView(t)
            val line = View(this)
            line.setBackgroundColor(LINE)
            filesBox.addView(line, LinearLayout.LayoutParams(MATCH, dp(1)))
        }
        if (list.isEmpty()) {
            val t = TextView(this)
            t.text = "Файлов нет. Нажмите «+ новый файл»."
            t.setTextColor(DIM)
            t.setPadding(dp(16), dp(16), dp(16), dp(16))
            filesBox.addView(t)
        }
    }

    private fun openFile(f: File) {
        currentFile = f
        loading = true
        val text = try {
            f.readText()
        } catch (e: Exception) {
            ""
        }
        editor.setText(text)
        loading = false
        modified = false
        updateTitle()
        scheduleHighlight()
    }

    private fun saveCurrent() {
        val f = currentFile ?: return
        if (!modified) return
        try {
            f.writeText(editor.text.toString())
            modified = false
            updateTitle()
        } catch (e: Exception) {
            toast("Не удалось сохранить файл")
        }
    }

    private fun updateTitle() {
        titleView.text = (currentFile?.name ?: "—") + (if (modified) " •" else "")
    }

    private fun normName(n: String): String? {
        var s = n.trim().replace(Regex("[^\\p{L}\\p{N}_.\\-]"), "_")
        if (s.isEmpty() || s.startsWith(".")) return null
        if (!s.contains('.')) s += ".py"
        return s
    }

    private fun dialogBuilder(title: String): AlertDialog.Builder =
        AlertDialog.Builder(this, android.R.style.Theme_DeviceDefault_Dialog_Alert).setTitle(title)

    private fun nameDialog(title: String, init: String, onOk: (String) -> Unit) {
        val et = EditText(this)
        et.setText(init)
        et.setSingleLine(true)
        dialogBuilder(title)
            .setView(et)
            .setPositiveButton("OK") { _, _ -> onOk(et.text.toString()) }
            .setNegativeButton("Отмена", null)
            .show()
    }

    private fun newFileDialog() {
        nameDialog("Новый файл", "program.py") { raw ->
            val name = normName(raw)
            if (name == null) {
                toast("Недопустимое имя")
            } else {
                val f = File(scriptsDir, name)
                if (!f.exists()) {
                    try {
                        f.writeText("# " + name + "\n\n")
                    } catch (e: Exception) {
                        toast("Не удалось создать файл")
                    }
                }
                saveCurrent()
                openFile(f)
                showTab(0)
            }
        }
    }

    private fun fileMenu(f: File) {
        dialogBuilder(f.name)
            .setItems(arrayOf("Переименовать", "Удалить")) { _, which ->
                if (which == 0) {
                    nameDialog("Переименовать", f.name) { raw ->
                        val name = normName(raw)
                        if (name == null) {
                            toast("Недопустимое имя")
                        } else if (f.renameTo(File(scriptsDir, name))) {
                            if (f == currentFile) currentFile = File(scriptsDir, name)
                            updateTitle()
                            refreshFiles()
                        } else {
                            toast("Не удалось переименовать")
                        }
                    }
                } else {
                    dialogBuilder("Удалить " + f.name + "?")
                        .setPositiveButton("Удалить") { _, _ ->
                            f.delete()
                            if (f == currentFile) {
                                currentFile = null
                                modified = false
                                loading = true
                                editor.setText("")
                                loading = false
                                updateTitle()
                            }
                            refreshFiles()
                        }
                        .setNegativeButton("Отмена", null)
                        .show()
                }
            }
            .show()
    }

    // ------------------------------------------------------------------ запуск и консоль
    private fun runCurrent() {
        if (host.running) {
            toast("Программа уже выполняется")
            return
        }
        if (currentFile == null) {
            newFileDialog()
            return
        }
        saveCurrent()
        val f = currentFile ?: return
        clearConsole()
        appendConsole("▶ " + f.name + "\n", err = false, dim = true)
        replMore = false
        showTab(1)
        host.runFile(f.absolutePath)
        updateButtons()
        updatePrompt()
    }

    private fun stopPressed() {
        if (!host.running) return
        val now = System.currentTimeMillis()
        if (now - lastStop < 3000) {
            hardRestart()
            return
        }
        lastStop = now
        host.stop()
        toast("Остановка… Если не помогло — нажмите ■ ещё раз (перезапуск)")
    }

    private fun hardRestart() {
        saveCurrent()
        val i = packageManager.getLaunchIntentForPackage(packageName)
        if (i != null) {
            i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK)
            startActivity(i)
        }
        Process.killProcess(Process.myPid())
    }

    private fun submit() {
        val line = inputEt.text.toString()
        inputEt.setText("")
        if (host.waitingInput) {
            appendConsole(line + "\n", err = false, dim = false)
            host.deliver(line)
        } else if (!host.running) {
            appendConsole(promptView.text.toString() + " " + line + "\n", err = false, dim = true)
            host.repl(line)
            updateButtons()
        } else {
            toast("Программа выполняется")
        }
    }

    private fun updatePrompt() {
        promptView.text = if (host.waitingInput) "›" else if (replMore) "..." else ">>>"
    }

    private fun updateButtons() {
        runBtn.setTextColor(if (host.running) DIM else ACCENT)
        stopBtn.setTextColor(if (host.running) ERR else DIM)
    }

    fun console(s: String, err: Boolean) {
        synchronized(outLock) {
            outBuf.add(Pair(s, err))
            if (!flushScheduled) {
                flushScheduled = true
                ui.postDelayed({ flushConsole() }, 30)
            }
        }
    }

    private fun flushConsole() {
        val items = synchronized(outLock) {
            val c = ArrayList(outBuf)
            outBuf.clear()
            flushScheduled = false
            c
        }
        for ((s, e) in items) appendConsole(s, err = e, dim = false)
        consoleScroll.post { consoleScroll.fullScroll(View.FOCUS_DOWN) }
    }

    private fun appendConsole(s: String, err: Boolean, dim: Boolean) {
        val sp = SpannableString(s)
        val color = if (err) ERR else if (dim) DIM else FG
        if (color != FG) sp.setSpan(ForegroundColorSpan(color), 0, sp.length, Spannable.SPAN_EXCLUSIVE_EXCLUSIVE)
        consoleView.append(sp)
        val len = consoleView.length()
        if (len > 300000) (consoleView.text as Editable).delete(0, len - 200000)
        consoleScroll.post { consoleScroll.fullScroll(View.FOCUS_DOWN) }
    }

    private fun clearConsole() {
        synchronized(outLock) { outBuf.clear() }
        consoleView.editableText?.clear()
    }

    // ---- вызовы из PyHost (в потоке интерфейса)
    fun inputWaitChanged(flag: Boolean) {
        updatePrompt()
        if (flag) {
            showTab(1)
            inputEt.requestFocus()
            val imm = getSystemService(INPUT_METHOD_SERVICE) as InputMethodManager
            imm.showSoftInput(inputEt, 0)
        }
    }

    fun runFinished(more: Boolean) {
        replMore = more
        updatePrompt()
        updateButtons()
        flushConsole()
    }

    // ---- окно GUI
    private fun callJs(code: String) {
        if (pageReady) web.evaluateJavascript(code, null) else pendingJs.add(code)
    }

    fun guiMessage(json: String) {
        callJs("window.onMsg(" + JSONObject.quote(json) + ")")
        if (!guiShown) {
            guiShown = true
            showTab(2)
        }
    }

    fun guiReset() {
        guiShown = false
        callJs("window.onMsg('{\"k\":\"reset\"}')")
    }

    // ------------------------------------------------------------------ подсветка и автоотступ
    private fun autoIndent(e: Editable, nl: Int) {
        val text = e.toString()
        val ls = text.lastIndexOf('\n', nl - 1) + 1
        val line = text.substring(ls, nl)
        var indent = line.takeWhile { it == ' ' }
        if (line.trimEnd().endsWith(":")) indent += "    "
        if (indent.isNotEmpty()) {
            busy = true
            e.insert(nl + 1, indent)
            busy = false
            editor.setSelection(nl + 1 + indent.length)
        }
    }

    private fun scheduleHighlight() {
        ui.removeCallbacks(hl)
        ui.postDelayed(hl, 150)
    }

    private fun highlight() {
        val e = editor.text
        for (sp in e.getSpans(0, e.length, ForegroundColorSpan::class.java)) e.removeSpan(sp)
        if (e.length > 40000) return
        val s = e.toString()
        paint(e, RE_KW, s, C_KW)
        paint(e, RE_NUM, s, C_NUM)
        paint(e, RE_STR, s, C_STR)
        paint(e, RE_CMT, s, C_CMT)
    }

    private fun paint(e: Editable, re: Regex, s: String, color: Int) {
        for (m in re.findAll(s)) {
            e.setSpan(ForegroundColorSpan(color), m.range.first, m.range.last + 1, Spannable.SPAN_EXCLUSIVE_EXCLUSIVE)
        }
    }

    private fun toast(s: String) {
        Toast.makeText(this, s, Toast.LENGTH_SHORT).show()
    }
}
