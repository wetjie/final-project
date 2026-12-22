package com.gaitsafe.app

import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.media.RingtoneManager
import android.os.Build
import android.os.Bundle
import android.os.VibrationEffect
import android.os.Vibrator
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        createAlertChannel()
    }

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "gaitsafe/alert").setMethodCallHandler { call, result ->
            if (call.method == "play") {
                playAlert()
                result.success(null)
            } else {
                result.notImplemented()
            }
        }
    }

    /**
     * A possible fall while the app is open (docs/app-issues.md U89): Android shows no notification then, so the app
     * makes the phone's own notification sound and the channel's vibration. The sound follows the notification volume.
     */
    private fun playAlert() {
        val sound = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION)
        RingtoneManager.getRingtone(applicationContext, sound)?.play()
        val vibrator = getSystemService(Context.VIBRATOR_SERVICE) as? Vibrator ?: return
        val pattern = longArrayOf(0, 400, 200, 400)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            vibrator.vibrate(VibrationEffect.createWaveform(pattern, -1))
        } else {
            @Suppress("DEPRECATION")
            vibrator.vibrate(pattern, -1)
        }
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
