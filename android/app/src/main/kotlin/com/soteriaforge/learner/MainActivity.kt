package com.soteriaforge.learner

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import com.soteriaforge.forgecore.Lessons
import com.soteriaforge.learner.ui.ForgeTheme
import com.soteriaforge.learner.ui.WelcomeScreen

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        // Android 15+ draws apps edge to edge anyway; opting in on older versions too keeps
        // the layout the same everywhere (screens pad themselves with safeDrawingPadding).
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)

        val coreFormat = lessonEngineFormat()
        setContent {
            ForgeTheme {
                WelcomeScreen(coreFormat = coreFormat, onSignIn = { /* phase 1: sign-in flow */ })
            }
        }
    }

    /** Asks the Rust core for its lesson format; null if libforge_native.so didn't load. */
    private fun lessonEngineFormat(): Int? = try {
        Lessons.formatVersion
    } catch (e: Throwable) {
        // UnsatisfiedLinkError is an Error, not an Exception, hence Throwable.
        null
    }
}
