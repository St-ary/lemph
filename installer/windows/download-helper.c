/* Tiny Windows download helper used by the Lemph Browser NSIS setup. */
#include <windows.h>
#include <urlmon.h>
#include <shellapi.h>

int wmain(int argc, wchar_t **argv) {
    if (argc < 3 || !argv[1] || !argv[2]) return 2;
    HRESULT hr = URLDownloadToFileW(NULL, argv[1], argv[2], 0, NULL);
    if (FAILED(hr)) {
        return 1;
    }
    return 0;
}
