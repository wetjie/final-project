package com.gaitsafe.app

import android.app.NotificationChannel
import android.app.NotificationManager
import android.os.Build
import android.os.Bundle
import io.flutter.embedding.android.FlutterActivity

class MainActivity : FlutterActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        createAlertChannel()
    }

    /**
     * The channel the backend sends alerts to (backend/app/push_fcm.py). Without it Android used Firebase's fallback
     * channel: no vibration and no pop-up on the owner's phone (docs/app-issues.md U21, 23 Nov 2026). Creating a
     * channel that already exists changes nothing, so the family's own later choices in the phone settings are kept.
     */
    private fun createAlertChannel() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return
        val channel = NotificationChannel("gaitsafe_alerts", "Walking alerts", NotificationManager.IMPORTANCE_HIGH).apply {
            description = "Changes in his walking and sway checks"
            enableVibration(true)
            vibrationPattern = longArrayOf(0, 400, 200, 400)
        }
        getSystemService(NotificationManager::class.java)?.createNotificationChannel(channel)
    }
}
