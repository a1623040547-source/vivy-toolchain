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
