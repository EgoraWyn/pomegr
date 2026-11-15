package com.pomegr

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import com.google.gson.JsonParser
import com.pomegr.browser.SettingsStore
import com.pomegr.utils.EnvironmentUtils
import com.pomegr.utils.TestFileUtils
import org.junit.Assert.*
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import java.io.File

@RunWith(RobolectricTestRunner::class)
@Config(manifest = Config.NONE, application = TestApplication::class)
class EnvironmentsTest {

    lateinit var settingStore: SettingsStore
    private lateinit var context: Context

    @Before
    fun setup() {
        val app = ApplicationProvider.getApplicationContext<TestApplication>()
        settingStore = SettingsStore.getInstance(app)
        context = ApplicationProvider.getApplicationContext()
    }

    @Test
    fun testNullRemoteProperties() {
        settingStore.setRemoteProperties(null)
        assertNull(settingStore.remoteProperties)
    }

    @Test
    fun testNotNullRemoteProperties() {
        settingStore.setRemoteProperties(TestFileUtils.readTextFile(javaClass.classLoader!!, "environments/testNoEnvs.json"))
        assertNotNull(settingStore.remoteProperties)
    }

    @Test
    fun `Environments for a target version`() {
        settingStore.setRemoteProperties(TestFileUtils.readTextFile(javaClass.classLoader!!,"environments/targetVersionEnvs.json"))
        val env = EnvironmentUtils.getExternalEnvironments(context, "1")
        assertNotNull(env)
        assertEquals(env.size, 2)
    }

    @Test
    fun `Environments do not exist for a target version, we fallback to the most recent ones`() {
        settingStore.setRemoteProperties(TestFileUtils.readTextFile(javaClass.classLoader!!,"environments/previousVersionEnvs.json"))
        val env = EnvironmentUtils.getExternalEnvironments(context, "2")
        assertNotNull(env)
        assertEquals(env.size, 2)
    }

    @Test
    fun `Environment exist for the target version`() {
        settingStore.setRemoteProperties(TestFileUtils.readTextFile(javaClass.classLoader!!,"environments/targetVersionEnvs.json"))
        val env = EnvironmentUtils.getExternalEnvironmentById(context, "pomegr", "1")
        assertNotNull(env)
        assertEquals(env?.value, "pomegr")
        assertEquals(env?.title, "Pomegr")
        assertEquals(env?.thumbnail, "https://example.com/envs/forest/thumbnail.jpg")
        assertEquals(env?.payload, "https://example.com/envs/forest/space.zip")
    }

    @Test
    fun `Environment does not exist for the target version, we fallback to the most recent one`() {
        settingStore.setRemoteProperties(TestFileUtils.readTextFile(javaClass.classLoader!!,"environments/previousVersionEnvs.json"))
        val env = EnvironmentUtils.getExternalEnvironmentById(context, "pomegr", "2")
        assertNotNull(env)
        assertEquals(env?.value, "pomegr")
        assertEquals(env?.title, "Pomegr")
        assertEquals(env?.thumbnail, "https://example.com/envs/forest/thumbnail.jpg")
        assertEquals(env?.payload, "https://example.com/envs/forest/space.zip")
    }

    @Test
    fun `Environment does not exist for any version`() {
        settingStore.setRemoteProperties(TestFileUtils.readTextFile(javaClass.classLoader!!,"environments/testNoEnvs.json"))
        val env = EnvironmentUtils.getExternalEnvironmentById(context, "test", "2")
        assertNull(env)
    }

    @Test
    fun `Environment by payload url`() {
        settingStore.setRemoteProperties(TestFileUtils.readTextFile(javaClass.classLoader!!,"environments/targetVersionEnvs.json"))
        val expected = settingStore.remoteProperties!!["1"]!!.environments!![0]
        val payload = requireNotNull(EnvironmentUtils.getEnvironmentPayload(expected))
        val env = EnvironmentUtils.getExternalEnvironmentByPayload(context, payload, "11")
        assertNotNull(env)
        assertEquals(env?.value, "pomegr")
        assertEquals(env?.title, "Pomegr")
        assertEquals(env?.thumbnail, "https://example.com/envs/forest/thumbnail.jpg")
        assertEquals(env?.payload, "https://example.com/envs/forest/space.zip")
    }

    @Test
    fun `Environment is builtin`() {
        assertTrue(EnvironmentUtils.isBuiltinEnvironment(context, "void"))
        assertTrue(EnvironmentUtils.isBuiltinEnvironment(context, "pomegr"))
        assertTrue(EnvironmentUtils.isBuiltinEnvironment(context, "cyberpunk"))
    }

    @Test
    fun `Environment is external`() {
        settingStore.setRemoteProperties(TestFileUtils.readTextFile(javaClass.classLoader!!,"environments/targetVersionEnvs.json"))
        val isExternal = EnvironmentUtils.isExternalEnvironment(context, "pomegr", "1")
        assertTrue(isExternal)
    }

    @Test
    fun `Environment is not external`() {
        settingStore.setRemoteProperties(TestFileUtils.readTextFile(javaClass.classLoader!!,"environments/testNoEnvs.json"))
        val isExternal = EnvironmentUtils.isExternalEnvironment(context, "pomegr", "1")
        assertFalse(isExternal)
    }

    @Test
    fun `External environment path`() {
        val cacheDir = context.cacheDir.absolutePath
        assertNotNull(cacheDir)

        val path = File(cacheDir, EnvironmentUtils.ENVS_FOLDER + "/pomegr")
        assertNotNull(path)

        val actualPath = EnvironmentUtils.getExternalEnvPath(context, "pomegr")
        assertNotNull(actualPath)

        assertEquals(path.absolutePath, actualPath)
    }

    @Test
    fun `External environment is not ready`() {
        val isReady = EnvironmentUtils.isExternalEnvReady(context, "pomegr")
        assertFalse(isReady)
    }

    @Test
    fun `External environment is ready`() {
        val actualPath = EnvironmentUtils.getExternalEnvPath(context, "pomegr")
        assertNotNull(actualPath)

        val dir = File(actualPath!!)
        assertNotNull(dir)
        dir.mkdirs()

        val fileNames = listOf("negx.png", "negy.png", "negz.png", "posx.png", "posy.png", "posz.png")
        for (fileName in fileNames) {
            val file = File(dir, fileName)
            assertTrue(file.createNewFile())
        }

        val isReady = EnvironmentUtils.isExternalEnvReady(context, "pomegr")
        assertTrue(isReady)
    }

    @Test
    fun `Fallback selects 1_10 over 1_9 and unsupported version names`() {
        val json = TestFileUtils.readTextFile(javaClass.classLoader!!, "environments/versionOrderEnvs.json")
        val properties = JsonParser.parseString(json).asJsonObject
        properties.add("broken", properties["1.9"])
        settingStore.setRemoteProperties(properties.toString())

        val expected = settingStore.remoteProperties!!["1.10"]!!.environments!!
        val env = expected[1]
        val payload = requireNotNull(EnvironmentUtils.getEnvironmentPayload(env))
        assertArrayEquals(expected, EnvironmentUtils.getExternalEnvironments(context, "1.10.1"))
        assertEquals(env, EnvironmentUtils.getExternalEnvironmentById(context, env.value, "1.10.1"))
        assertEquals(env, EnvironmentUtils.getExternalEnvironmentByPayload(context, payload, "1.10.1"))
    }

}
