package com.pypocket.app

import com.chaquo.python.Python
import java.util.concurrent.Executors

/** Объект, методы которого вызывает Python (runner.py / _gui.py). */
class PyBridge(private val host: PyHost) {
    fun write(s: String, err: Boolean) {
        host.onOutput(s, err)
    }

    fun gui(json: String) {
        host.onGui(json)
    }

    fun guiReset() {
        host.onGuiReset()
    }

    fun inputWait(flag: Boolean) {
        host.onInputWait(flag)
    }

    fun done(ok: Boolean, more: Boolean) {
        host.onDone(ok, more)
    }
}

/** Все вызовы в Python идут через один фоновый поток, чтобы не блокировать интерфейс. */
class PyHost(private val activity: MainActivity) {
    private val io = Executors.newSingleThreadExecutor()
    private val bridge = PyBridge(this)

    @Volatile
    var running = false

    @Volatile
    var waitingInput = false

    private fun mod(name: String) = Python.getInstance().getModule(name)

    fun start() {
        io.execute {
            try {
                mod("runner").callAttr("setup", bridge, activity.filesDir.absolutePath)
            } catch (e: Throwable) {
                onOutput("Ошибка запуска Python: $e\n", true)
            }
        }
    }

    fun runFile(path: String) {
        running = true
        io.execute {
            try {
                mod("runner").callAttr("start_file", path)
            } catch (e: Throwable) {
                onOutput("$e\n", true)
                onDone(false, false)
            }
        }
    }

    fun repl(line: String) {
        running = true
        io.execute {
            try {
                mod("runner").callAttr("start_repl", line)
            } catch (e: Throwable) {
                onOutput("$e\n", true)
                onDone(false, false)
            }
        }
    }

    fun deliver(line: String) {
        io.execute {
            try {
                mod("runner").callAttr("deliver", line)
            } catch (e: Throwable) {
                onOutput("$e\n", true)
            }
        }
    }

    fun stop() {
        io.execute {
            try {
                mod("runner").callAttr("stop")
            } catch (e: Throwable) {
                onOutput("$e\n", true)
            }
        }
    }

    fun guiEvent(json: String) {
        io.execute {
            try {
                mod("_gui").callAttr("push_event", json)
            } catch (e: Throwable) {
                // событие потеряно — не критично
            }
        }
    }

    // ---- вызовы из Python (приходят из потока "user") ----
    fun onOutput(s: String, err: Boolean) {
        activity.console(s, err)
    }

    fun onGui(json: String) {
        activity.runOnUiThread { activity.guiMessage(json) }
    }

    fun onGuiReset() {
        activity.runOnUiThread { activity.guiReset() }
    }

    fun onInputWait(flag: Boolean) {
        waitingInput = flag
        activity.runOnUiThread { activity.inputWaitChanged(flag) }
    }

    fun onDone(ok: Boolean, more: Boolean) {
        running = false
        waitingInput = false
        activity.runOnUiThread { activity.runFinished(more) }
    }
}
