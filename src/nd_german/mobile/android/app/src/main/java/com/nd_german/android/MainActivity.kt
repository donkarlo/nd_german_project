package com.nd_german.android

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import com.nd_german.android.ui.GermanApp
import com.nd_german.android.ui.GermanViewModel
import com.nd_german.android.ui.theme.NDGermanTheme

class MainActivity : ComponentActivity() {
    private val viewModel: GermanViewModel by viewModels {
        GermanViewModel.Factory(application as GermanApplication)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        (application as GermanApplication).monetization.start(this)
        setContent {
            NDGermanTheme { GermanApp(viewModel) }
        }
    }

    override fun onResume() {
        super.onResume()
        viewModel.finishRemoteAuthentication()
        (application as GermanApplication).monetization.refreshPurchases()
    }
}
