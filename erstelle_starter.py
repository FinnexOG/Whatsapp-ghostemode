from pathlib import Path
from textwrap import dedent

ROOT = Path("UniverseStarter")

FILES = {
    "settings.gradle": r"""
        pluginManagement {
            repositories {
                google()
                mavenCentral()
                gradlePluginPortal()
            }
        }
        dependencyResolutionManagement {
            repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
            repositories {
                google()
                mavenCentral()
            }
        }
        rootProject.name = "UniverseStarter"
        include(":app")
    """,
    "build.gradle": r"""
        plugins {
            id 'com.android.application' version '8.7.3' apply false
        }
    """,
    "gradle.properties": r"""
        org.gradle.jvmargs=-Xmx2048m -Dfile.encoding=UTF-8
    """,
    "app/build.gradle": r"""
        plugins {
            id 'com.android.application'
        }

        android {
            namespace 'de.codire.universestarter'
            compileSdk 35

            defaultConfig {
                applicationId "de.codire.universestarter"
                minSdk 26
                targetSdk 35
                versionCode 1
                versionName "1.0"
            }
        }
    """,
    "app/src/main/AndroidManifest.xml": r"""
        <?xml version="1.0" encoding="utf-8"?>
        <manifest xmlns:android="http://schemas.android.com/apk/res/android">
            <uses-permission android:name="android.permission.SYSTEM_ALERT_WINDOW"/>
            <uses-permission android:name="android.permission.FOREGROUND_SERVICE"/>
            <uses-permission android:name="android.permission.FOREGROUND_SERVICE_SPECIAL_USE"/>

            <queries>
                <package android:name="com.sunday.myLittleUniverse"/>
            </queries>

            <application
                android:allowBackup="false"
                android:label="Universe Starter"
                android:theme="@android:style/Theme.Material.NoActionBar">
                <activity
                    android:name=".MainActivity"
                    android:exported="true">
                    <intent-filter>
                        <action android:name="android.intent.action.MAIN"/>
                        <category android:name="android.intent.category.LAUNCHER"/>
                    </intent-filter>
                </activity>

                <service
                    android:name=".OverlayService"
                    android:exported="false"
                    android:foregroundServiceType="specialUse">
                    <property
                        android:name="android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE"
                        android:value="User-requested floating companion menu visible over an installed game; no game memory access"/>
                </service>
            </application>
        </manifest>
    """,
    "app/src/main/java/de/codire/universestarter/MainActivity.java": r"""
        package de.codire.universestarter;

        import android.app.Activity;
        import android.content.Intent;
        import android.graphics.Color;
        import android.net.Uri;
        import android.os.Bundle;
        import android.provider.Settings;
        import android.widget.Button;
        import android.widget.LinearLayout;
        import android.widget.TextView;
        import android.widget.Toast;

        public class MainActivity extends Activity {
            private static final String GAME = "com.sunday.myLittleUniverse";

            @Override
            public void onCreate(Bundle state) {
                super.onCreate(state);

                LinearLayout layout = new LinearLayout(this);
                layout.setOrientation(LinearLayout.VERTICAL);
                layout.setPadding(32, 56, 32, 32);
                layout.setBackgroundColor(Color.rgb(19, 25, 39));

                TextView title = new TextView(this);
                title.setText("Universe Starter");
                title.setTextSize(28);
                title.setTextColor(Color.WHITE);
                layout.addView(title);

                TextView explanation = new TextView(this);
                explanation.setText(
                    "\nStartet My Little Universe mit einem schwebenden Menü.\n\n" +
                    "Kein Memory-Editor: Diese App kann ohne entsprechende " +
                    "Systemrechte keine Werte im Spiel lesen oder ändern.\n\n" +
                    "Erlaube zuerst „Über anderen Apps anzeigen“.\n"
                );
                explanation.setTextColor(Color.LTGRAY);
                explanation.setTextSize(16);
                layout.addView(explanation);

                Button permission = new Button(this);
                permission.setText("Overlay-Berechtigung öffnen");
                permission.setOnClickListener(v -> {
                    Intent settings = new Intent(
                        Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                        Uri.parse("package:" + getPackageName())
                    );
                    startActivity(settings);
                });
                layout.addView(permission);

                Button start = new Button(this);
                start.setText("Spiel mit Menü starten");
                start.setOnClickListener(v -> startGame());
                layout.addView(start);

                Button stop = new Button(this);
                stop.setText("Schwebendes Menü beenden");
                stop.setOnClickListener(v ->
                    stopService(new Intent(this, OverlayService.class))
                );
                layout.addView(stop);

                setContentView(layout);
            }

            private void startGame() {
                if (!Settings.canDrawOverlays(this)) {
                    Toast.makeText(
                        this, "Bitte zuerst die Overlay-Berechtigung erlauben.",
                        Toast.LENGTH_LONG
                    ).show();
                    return;
                }

                Intent gameIntent =
                    getPackageManager().getLaunchIntentForPackage(GAME);

                if (gameIntent == null) {
                    Toast.makeText(
                        this,
                        "My Little Universe wurde nicht gefunden.",
                        Toast.LENGTH_LONG
                    ).show();
                    return;
                }

                try {
                    startForegroundService(
                        new Intent(this, OverlayService.class)
                    );
                    startActivity(gameIntent);
                } catch (Exception error) {
                    stopService(new Intent(this, OverlayService.class));
                    Toast.makeText(
                        this, "Start fehlgeschlagen: " + error.getMessage(),
                        Toast.LENGTH_LONG
                    ).show();
                }
            }
        }
    """,
    "app/src/main/java/de/codire/universestarter/OverlayService.java": r"""
        package de.codire.universestarter;

        import android.app.Notification;
        import android.app.NotificationChannel;
        import android.app.NotificationManager;
        import android.app.PendingIntent;
        import android.app.Service;
        import android.content.Intent;
        import android.content.pm.ServiceInfo;
        import android.graphics.Color;
        import android.graphics.PixelFormat;
        import android.os.Build;
        import android.os.IBinder;
        import android.provider.Settings;
        import android.view.Gravity;
        import android.view.MotionEvent;
        import android.view.WindowManager;
        import android.widget.Button;
        import android.widget.LinearLayout;
        import android.widget.TextView;

        public class OverlayService extends Service {
            private WindowManager manager;
            private LinearLayout panel;

            @Override
            public void onCreate() {
                super.onCreate();

                NotificationManager notifications =
                    getSystemService(NotificationManager.class);

                notifications.createNotificationChannel(
                    new NotificationChannel(
                        "overlay",
                        "Schwebendes Menü",
                        NotificationManager.IMPORTANCE_LOW
                    )
                );

                PendingIntent openApp = PendingIntent.getActivity(
                    this,
                    0,
                    new Intent(this, MainActivity.class),
                    PendingIntent.FLAG_IMMUTABLE |
                    PendingIntent.FLAG_UPDATE_CURRENT
                );

                Notification notification = new Notification.Builder(
                    this, "overlay"
                )
                    .setSmallIcon(android.R.drawable.ic_dialog_info)
                    .setContentTitle("Universe Starter")
                    .setContentText("Das schwebende Menü ist aktiv.")
                    .setContentIntent(openApp)
                    .setOngoing(true)
                    .build();

                if (Build.VERSION.SDK_INT >= 34) {
                    startForeground(
                        1, notification,
                        ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE
                    );
                } else {
                    startForeground(1, notification);
                }

                if (!Settings.canDrawOverlays(this)) {
                    stopSelf();
                    return;
                }

                manager = getSystemService(WindowManager.class);
                panel = new LinearLayout(this);
                panel.setOrientation(LinearLayout.VERTICAL);
                panel.setPadding(dp(12), dp(8), dp(12), dp(8));
                panel.setBackgroundColor(Color.rgb(28, 36, 53));

                TextView handle = new TextView(this);
                handle.setText("☰ Universe-Menü · ziehen");
                handle.setTextColor(Color.WHITE);
                handle.setTextSize(16);
                handle.setPadding(0, dp(8), 0, dp(8));
                panel.addView(handle);

                LinearLayout content = new LinearLayout(this);
                content.setOrientation(LinearLayout.VERTICAL);

                TextView info = new TextView(this);
                info.setText(
                    "Starter / Begleitmenü\n\n" +
                    "Kein Zugriff auf den Spielspeicher.\n" +
                    "Keine Änderung von Holz, Stein oder Münzen."
                );
                info.setTextColor(Color.LTGRAY);
                info.setTextSize(14);
                content.addView(info);

                Button close = new Button(this);
                close.setText("Menü schließen");
                close.setOnClickListener(v -> stopSelf());
                content.addView(close);
                panel.addView(content);

                Button toggle = new Button(this);
                toggle.setText("Ein-/Ausklappen");
                toggle.setOnClickListener(v ->
                    content.setVisibility(
                        content.getVisibility() == android.view.View.VISIBLE
                            ? android.view.View.GONE
                            : android.view.View.VISIBLE
                    )
                );
                panel.addView(toggle);

                WindowManager.LayoutParams params =
                    new WindowManager.LayoutParams(
                        dp(260),
                        WindowManager.LayoutParams.WRAP_CONTENT,
                        WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
                        WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE,
                        PixelFormat.TRANSLUCENT
                    );

                params.gravity = Gravity.TOP | Gravity.LEFT;
                params.x = dp(16);
                params.y = dp(100);

                handle.setOnTouchListener(new android.view.View.OnTouchListener() {
                    private int initialX;
                    private int initialY;
                    private float touchX;
                    private float touchY;

                    @Override
                    public boolean onTouch(
                        android.view.View view, MotionEvent event
                    ) {
                        switch (event.getActionMasked()) {
                            case MotionEvent.ACTION_DOWN:
                                initialX = params.x;
                                initialY = params.y;
                                touchX = event.getRawX();
                                touchY = event.getRawY();
                                return true;

                            case MotionEvent.ACTION_MOVE:
                                params.x = initialX +
                                    (int) (event.getRawX() - touchX);
                                params.y = initialY +
                                    (int) (event.getRawY() - touchY);
                                manager.updateViewLayout(panel, params);
                                return true;

                            case MotionEvent.ACTION_UP:
                                view.performClick();
                                return true;

                            case MotionEvent.ACTION_CANCEL:
                                return true;

                            default:
                                return false;
                        }
                    }
                });

                try {
                    manager.addView(panel, params);
                } catch (RuntimeException error) {
                    stopSelf();
                }
            }

            private int dp(int value) {
                return Math.round(
                    value * getResources().getDisplayMetrics().density
                );
            }

            @Override
            public int onStartCommand(Intent intent, int flags, int startId) {
                return START_NOT_STICKY;
            }

            @Override
            public void onDestroy() {
                if (manager != null && panel != null &&
                    panel.isAttachedToWindow()) {
                    manager.removeView(panel);
                }
                stopForeground(STOP_FOREGROUND_REMOVE);
                super.onDestroy();
            }

            @Override
            public IBinder onBind(Intent intent) {
                return null;
            }
        }
    """,
    "README.txt": r"""
        Universe Starter

        Voraussetzungen zum Bauen:
        - Python 3 zum Erzeugen des Projekts
        - Android Studio mit Unterstützung für Android Gradle Plugin 8.7.3
        - JDK 17 und Android SDK 35
        - Internet für den ersten Download der Build-Werkzeuge

        Anleitung:
        1. erstelle_starter.py mit Python ausführen.
        2. Den Ordner UniverseStarter in Android Studio öffnen.
        3. Gradle-Synchronisierung durchführen und angebotene SDK-Komponenten
           installieren.
        4. Falls Android Studio eine Gradle-Distribution verlangt, Gradle 8.9
           in den Gradle-Einstellungen auswählen bzw. konfigurieren.
           Dieses Projekt enthält keinen Gradle Wrapper.
        5. Über das Build-Menü eine Debug-APK erzeugen.
        6. Die APK unter app/build/outputs/apk/debug/app-debug.apk auf das
           Android-Handy übertragen und installieren.
        7. Universe Starter öffnen und die Berechtigung
           "Über anderen Apps anzeigen" erlauben.
        8. Zurückkehren und "Spiel mit Menü starten" drücken.

        Einschränkungen:
        - Dies ist kein Memory-Editor oder modifizierter Spielclient.
        - Das Menü kann keine Werte in My Little Universe ändern.
        - Das Spiel muss separat installiert sein.
        - Manche Geräte oder Spiele unterdrücken schwebende Fenster.
        - Die Paketkennung com.sunday.myLittleUniverse wird verwendet.
          Andere Varianten mit abweichender Kennung werden nicht gefunden.
        - Das Projekt wurde hier nicht kompiliert oder auf einem Gerät getestet.
        - Zum Entfernen des Menüs "Menü schließen" drücken oder die
          Starter-App öffnen und "Schwebendes Menü beenden" wählen.
    """,
}

def main():
    for relative_path, content in FILES.items():
        destination = ROOT / relative_path
        if destination.exists():
            raise SystemExit(
                f"Abbruch: {destination} existiert bereits. "
                "Bitte vorhandenen Projektordner umbenennen oder entfernen."
            )

    for relative_path, content in FILES.items():
        destination = ROOT / relative_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            dedent(content).strip() + "\n",
            encoding="utf-8",
        )

    print(f"Projekt erstellt: {ROOT.resolve()}")
    print("Öffne diesen Ordner in Android Studio.")
    print("Die Bauanleitung steht in README.txt.")
    print("Dies ist ein Spielstarter mit Overlay, kein Spiel-Memory-Editor.")

if __name__ == "__main__":
    main()
