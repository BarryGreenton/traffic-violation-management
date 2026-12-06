package org.course.trafficdemo;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;
import java.io.File;
import java.io.FileNotFoundException;

public final class CameraPreviewProvider extends ContentProvider {
    static final Uri URI = Uri.parse("content://org.course.trafficdemo.camera/capture.jpg");

    @Override public boolean onCreate() { return true; }
    @Override public String getType(Uri uri) { return URI.equals(uri) ? "image/jpeg" : null; }
    @Override public Uri insert(Uri uri, ContentValues values) { throw new UnsupportedOperationException(); }
    @Override public int update(Uri uri, ContentValues values, String where, String[] args) { throw new UnsupportedOperationException(); }
    @Override public int delete(Uri uri, String where, String[] args) { throw new UnsupportedOperationException(); }

    @Override public Cursor query(Uri uri, String[] columns, String where, String[] args, String sort) {
        if (!URI.equals(uri)) return null;
        File photo = new File(getContext().getCacheDir(), "capture.jpg");
        MatrixCursor cursor = new MatrixCursor(new String[]{OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE});
        cursor.addRow(new Object[]{"capture.jpg", photo.length()});
        return cursor;
    }

    @Override public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
        if (!URI.equals(uri) || !"r".equals(mode)) throw new FileNotFoundException();
        File photo = new File(getContext().getCacheDir(), "capture.jpg");
        return ParcelFileDescriptor.open(photo, ParcelFileDescriptor.MODE_READ_ONLY);
    }
}
