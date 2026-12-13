package com.nd_german.android

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.enableEdgeToEdge
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import com.nd_german.android.ui.GermanApp
import com.nd_german.android.ui.GermanViewModel
import com.nd_german.android.ui.theme.NDGermanTheme

class MainActivity : ComponentActivity() {
    private val viewModel: GermanViewModel by viewModels {
        GermanViewModel.Factory(application as GermanApplication)
    }

    private var monetizationStarted = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            NDGermanTheme { GermanApp(viewModel) }
        }
    }

    override fun onResume() {
        super.onResume()
        viewModel.finishRemoteAuthentication()
    }

    override fun onPostResume() {
        super.onPostResume()
        // Compose must install the content window before UMP or billing can touch it.
        val monetization = (application as GermanApplication).monetization
        if (!monetizationStarted) {
            monetizationStarted = true
            monetization.start(this)
        } else {
            monetization.refreshPurchases()
        }
    }
}
