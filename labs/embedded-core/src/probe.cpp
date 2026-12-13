#include <godot_cpp/core/class_db.hpp>
#include <godot_cpp/godot.hpp>
#include <godot_cpp/classes/ref_counted.hpp>
#include <godot_cpp/variant/dictionary.hpp>
#include <godot_cpp/variant/string.hpp>
#include <dlfcn.h>
#include <unistd.h>
using namespace godot;

class EmbeddedProbe : public RefCounted {
    GDCLASS(EmbeddedProbe, RefCounted)
    void *handle = nullptr;
protected:
    static void _bind_methods() {
        ClassDB::bind_method(D_METHOD("inspect"), &EmbeddedProbe::inspect);
    }
public:
    ~EmbeddedProbe() {
        // Keep the loaded engine resident for process lifetime. No SDL init here.
    }
    Dictionary inspect() {
        Dictionary r;
        r["pid"] = static_cast<int64_t>(getpid());
        r["loaded"] = false;
        r["snapshot_symbol"] = false;
        r["entry_symbol"] = false;
        r["jni_symbol"] = false;
        r["simulation_started"] = false;
        r["snapshot_bytes"] = -1;
        if (!handle) {
            dlerror();
            handle = dlopen("libfootball_core.so", RTLD_NOW | RTLD_LOCAL);
            if (!handle) {
                const char *error = dlerror();
                r["error"] = String::utf8(error ? error : "dlopen failed");
                return r;
            }
        }
        r["loaded"] = true;
        auto snapshot = reinterpret_cast<int (*)(char *, int)>(dlsym(handle, "soccerhype_snapshot"));
        r["snapshot_symbol"] = snapshot != nullptr;
        r["entry_symbol"] = dlsym(handle, "SDL_main") != nullptr;
        r["jni_symbol"] = dlsym(handle, "JNI_OnLoad") != nullptr;
        // Snapshot ABI is documented as thread-safe, returns 0 before kickoff.
        if (snapshot) r["snapshot_bytes"] = snapshot(nullptr, 0);
        return r;
    }
};

static void initialize(ModuleInitializationLevel level) {
    if (level == MODULE_INITIALIZATION_LEVEL_SCENE) GDREGISTER_CLASS(EmbeddedProbe);
}
static void uninitialize(ModuleInitializationLevel) {}
extern "C" GDExtensionBool GDE_EXPORT embedded_probe_init(
    GDExtensionInterfaceGetProcAddress get_proc_address,
    GDExtensionClassLibraryPtr library,
    GDExtensionInitialization *initialization) {
    GDExtensionBinding::InitObject init(get_proc_address, library, initialization);
    init.register_initializer(initialize);
    init.register_terminator(uninitialize);
    init.set_minimum_library_initialization_level(MODULE_INITIALIZATION_LEVEL_SCENE);
    return init.init();
}
