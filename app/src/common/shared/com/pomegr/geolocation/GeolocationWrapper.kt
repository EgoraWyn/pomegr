package com.pomegr.geolocation

import android.content.Context
import android.util.Log
import com.pomegr.browser.SettingsStore
import com.pomegr.browser.engine.EngineProvider
import com.pomegr.utils.SystemUtils
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.GlobalScope
import kotlinx.coroutines.future.future
import kotlinx.coroutines.launch
import mozilla.components.service.location.LocationService
import mozilla.components.service.location.MozillaLocationService
import java.net.SocketTimeoutException
import java.util.concurrent.CompletableFuture

object GeolocationWrapper {
    private val LOGTAG = SystemUtils.createLogtag(GeolocationWrapper::class.java)

    fun update(context: Context) {
        val locationService = MozillaLocationService(
                context,
                EngineProvider.getDefaultClient(context),
                com.pomegr.BuildConfig.MLS_TOKEN
        )
        CoroutineScope(Dispatchers.IO).launch {
            try {
                locationService.fetchRegion(true)?.run {
                    val data: GeolocationData = GeolocationData.create(countryCode, countryName)
                    SettingsStore.getInstance(context).geolocationData = data.toString()
                }
            } catch (e: SocketTimeoutException) {
                Log.w(LOGTAG, "The Mozilla Location Service (MLS) is not available.")
            }
        }
    }

    fun get(context: Context): CompletableFuture<LocationService.Region?> =
        GlobalScope.future {
            val locationService = MozillaLocationService(
                    context,
                    EngineProvider.getDefaultClient(context),
                    com.pomegr.BuildConfig.MLS_TOKEN
            )
            locationService.fetchRegion(false)
        }

}