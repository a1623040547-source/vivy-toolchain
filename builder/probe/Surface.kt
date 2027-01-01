@file:Suppress("DEPRECATION")

import android.graphics.ColorMatrix
import android.graphics.pdf.PdfRenderer
import android.net.rtp.AudioCodec
import android.net.sip.SipProfile
import android.net.ssl.SSLEngines
import android.os.ext.SdkExtensions
import java.awt.font.NumericShaper
import java.util.SequencedCollection
import java.util.concurrent.Future
import javax.net.ssl.SSLEngine

fun surface(pdf: PdfRenderer, engine: SSLEngine, values: SequencedCollection<String>, job: Future<String>) {
    ColorMatrix().setSaturation(0.5f)
    pdf.pdfFormType
    SSLEngines.exportKeyingMaterial(engine, "test", null, 16)
    SdkExtensions.getExtensionVersion(SdkExtensions.AD_SERVICES)
    SipProfile.Builder("test", "example.org").build()
    AudioCodec.getCodecs()
    NumericShaper.getShaper(NumericShaper.Range.ARABIC)
    values.reversed().first
    job.state() == Future.State.SUCCESS
}

fun recovered(canvas: android.graphics.RecordingCanvas, parcel: android.os.Parcel,
              context: android.content.Context) {
    canvas.drawColor(0)
    android.net.rtp.AudioGroup(context)
    parcel.writeTypedArray(arrayOf(android.os.Bundle()), 0)
    context.resources.getIdentifier("title", "string", "example.org")
    check(java.util.zip.ZipEntry.CENATT > 0)
    java.lang.SecurityManager().checkSystemClipboardAccess()
}

fun link(buffer: java.nio.MappedByteBuffer, day: java.time.LocalDate,
         method: java.lang.reflect.Executable): List<Any> =
    listOf(buffer.clear(), day.era, method.isAnnotationPresent(Deprecated::class.java))
