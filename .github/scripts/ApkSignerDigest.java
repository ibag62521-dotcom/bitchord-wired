import com.android.apksig.ApkVerifier;
import java.io.File;
import java.security.MessageDigest;
import java.util.HexFormat;

class ApkSignerDigest {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Expected one APK path");
        }
        var result = new ApkVerifier.Builder(new File(args[0])).build().verify();
        var signers = result.getSignerCertificates();
        if (!result.isVerified() || signers.size() != 1) {
            throw new IllegalStateException("Expected one verified APK signing certificate");
        }
        byte[] certificate = signers.get(0).getEncoded();
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(certificate);
        System.out.println(HexFormat.of().formatHex(digest));
    }
}
