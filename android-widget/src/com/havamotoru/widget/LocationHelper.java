package com.havamotoru.widget;

import android.Manifest;
import android.content.Context;
import android.content.pm.PackageManager;
import android.location.Location;
import android.location.LocationManager;

public final class LocationHelper {
    private static final String[] PROVIDERS = {"fused", LocationManager.NETWORK_PROVIDER, LocationManager.PASSIVE_PROVIDER, LocationManager.GPS_PROVIDER};

    private LocationHelper() {}

    public static boolean hasPermission(Context ctx) {
        return ctx.checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED
                || ctx.checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED;
    }

    public static double[] getLastKnownCoords(Context ctx) {
        if (!hasPermission(ctx)) {
            return null;
        }
        try {
            LocationManager lm = (LocationManager) ctx.getSystemService(Context.LOCATION_SERVICE);
            if (lm == null) {
                return null;
            }
            Location best = null;
            for (String provider : PROVIDERS) {
                try {
                    Location loc = lm.getLastKnownLocation(provider);
                    if (loc == null) {
                        continue;
                    }
                    if (best == null || loc.getTime() > best.getTime()) {
                        best = loc;
                    }
                } catch (SecurityException | IllegalArgumentException ignored) {
                    // Provider unavailable or permission denied for this provider
                }
            }
            if (best == null) {
                return null;
            }
            return new double[]{best.getLatitude(), best.getLongitude()};
        } catch (Exception ignored) {
            return null;
        }
    }
}
