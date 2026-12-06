// Offline research batch geometry, not a vehicle safety component.
#include <algorithm>
#include <cmath>
#include <cstddef>

#if defined(_WIN32)
#define EXPORT_API __declspec(dllexport)
#else
#define EXPORT_API
#endif

namespace {
constexpr double earth_radius = 6371000.0;
constexpr double radians = 3.14159265358979323846 / 180.0;

bool valid(double lat, double lon) {
    return std::isfinite(lat) && std::isfinite(lon) &&
           lat >= -90.0 && lat <= 90.0 && lon >= -180.0 && lon <= 180.0;
}
}

extern "C" EXPORT_API int autoguard_radius_abi_version() {
    return 1;
}

// Caller supplies count coordinate pairs and count output doubles.
// Return 0 on success, 1 for invalid input. No exceptions cross the ABI.
extern "C" EXPORT_API int autoguard_radius_distances(
    const double* coordinates, std::size_t count,
    double center_lat, double center_lon, double* output) {
    if (!valid(center_lat, center_lon)) {
        return 1;
    }
    if (count == 0) {
        return 0;
    }
    if (coordinates == nullptr || output == nullptr) {
        return 1;
    }
    const double phi2 = center_lat * radians;
    const double cos_phi2 = std::cos(phi2);
    for (std::size_t i = 0; i < count; ++i) {
        const double lat = coordinates[2 * i];
        const double lon = coordinates[2 * i + 1];
        if (!valid(lat, lon)) {
            return 1;
        }
        const double phi1 = lat * radians;
        const double dphi = (center_lat - lat) * radians;
        const double dlon = (center_lon - lon) * radians;
        const double s1 = std::sin(dphi / 2.0);
        const double s2 = std::sin(dlon / 2.0);
        const double a = std::clamp(
            s1 * s1 + std::cos(phi1) * cos_phi2 * s2 * s2, 0.0, 1.0);
        output[i] = earth_radius * 2.0 *
                    std::atan2(std::sqrt(a), std::sqrt(1.0 - a));
    }
    return 0;
}
