package com.example.videodownloader

import android.app.Activity
import android.content.ContentValues
import android.content.Intent
import android.media.MediaCodec
import android.media.MediaExtractor
import android.media.MediaMuxer
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import app.tauri.annotation.Command
import app.tauri.annotation.InvokeArg
import app.tauri.annotation.TauriPlugin
import app.tauri.plugin.Invoke
import app.tauri.plugin.JSObject
import app.tauri.plugin.Plugin
import java.io.File
import java.nio.ByteBuffer
import java.util.concurrent.Executors

@InvokeArg
class MergeArgs {
  lateinit var video: String
  lateinit var audio: String
  lateinit var output: String
}

@InvokeArg
class PublishArgs {
  lateinit var path: String
  lateinit var mime: String
}

@InvokeArg
class OpenArgs {
  lateinit var uri: String
  lateinit var mime: String
}

/** What yt-dlp does with ffmpeg on a computer, with the libraries of Android. */
@TauriPlugin
class MediaPlugin(private val activity: Activity) : Plugin(activity) {
  // commands arrive on the main thread, which must not wait for files
  private val worker = Executors.newSingleThreadExecutor()

  private fun work(invoke: Invoke, task: () -> JSObject) = worker.execute {
    try {
      invoke.resolve(task())
    } catch (e: Exception) {
      invoke.reject(e.message ?: e.toString())
    }
  }

  /** One MP4 from the picture of `video` and the sound of `audio`, without re-encoding. */
  @Command
  fun merge(invoke: Invoke) {
    val args = invoke.parseArgs(MergeArgs::class.java)
    work(invoke) {
      val muxer = MediaMuxer(args.output, MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4)
      val inputs = listOf(args.video to "video/", args.audio to "audio/").map { (path, kind) ->
        val extractor = MediaExtractor().apply { setDataSource(path) }
        val track = (0 until extractor.trackCount).first {
          extractor.getTrackFormat(it).getString("mime")!!.startsWith(kind)
        }
        extractor.selectTrack(track)
        extractor to muxer.addTrack(extractor.getTrackFormat(track))
      }
      try {
        muxer.start()
        val buffer = ByteBuffer.allocateDirect(4 shl 20)
        val info = MediaCodec.BufferInfo()
        while (true) {
          // the earliest sample of both: a player reads them together
          val (extractor, track) = inputs.filter { it.first.sampleTime >= 0 }
            .minByOrNull { it.first.sampleTime } ?: break
          val size = extractor.readSampleData(buffer, 0)
          val key = extractor.sampleFlags and MediaExtractor.SAMPLE_FLAG_SYNC != 0
          info.set(0, size, extractor.sampleTime, if (key) MediaCodec.BUFFER_FLAG_KEY_FRAME else 0)
          muxer.writeSampleData(track, buffer, info)
          extractor.advance()
        }
        muxer.stop()
      } finally {
        muxer.release()
        inputs.forEach { it.first.release() }
      }
      JSObject()
    }
  }

  /** Move a file of the app to the Downloads that the user sees; returns its address. */
  @Command
  fun publish(invoke: Invoke) {
    val args = invoke.parseArgs(PublishArgs::class.java)
    work(invoke) {
      val file = File(args.path)
      if (Build.VERSION.SDK_INT < Build.VERSION_CODES.Q) {
        throw IllegalStateException("saving to Downloads needs Android 10")
      }
      val resolver = activity.contentResolver
      val values = ContentValues().apply {
        put(MediaStore.Downloads.DISPLAY_NAME, file.name)
        put(MediaStore.Downloads.MIME_TYPE, args.mime)
        put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS)
        put(MediaStore.Downloads.IS_PENDING, 1)
      }
      val uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values)!!
      try {
        resolver.openOutputStream(uri)!!.use { out -> file.inputStream().use { it.copyTo(out) } }
      } catch (e: Exception) {
        resolver.delete(uri, null, null)
        throw e
      }
      resolver.update(uri, ContentValues().apply { put(MediaStore.Downloads.IS_PENDING, 0) }, null, null)
      file.delete()
      JSObject().put("uri", uri.toString())
    }
  }

  /** Show a published file in the user's player. */
  @Command
  fun open(invoke: Invoke) {
    val args = invoke.parseArgs(OpenArgs::class.java)
    val intent = Intent(Intent.ACTION_VIEW)
      .setDataAndType(Uri.parse(args.uri), args.mime)
      .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    try {
      activity.startActivity(intent)
      invoke.resolve()
    } catch (e: Exception) {
      invoke.reject(e.message ?: e.toString())
    }
  }
}
