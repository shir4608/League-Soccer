#include <godot_cpp/core/class_db.hpp>
#include <godot_cpp/godot.hpp>
#include <godot_cpp/classes/ref_counted.hpp>
#include <godot_cpp/variant/dictionary.hpp>
#include <godot_cpp/variant/string.hpp>
#include <godot_cpp/variant/packed_byte_array.hpp>
#include <cstring>
#include <dlfcn.h>
#include <unistd.h>
#include <atomic>
#include <thread>
#include <string>
#include <vector>
#include <cstdio>
#include <sys/resource.h>
using namespace godot;
namespace {
void* core=nullptr;
using RunFn=int(*)(const char*);
using StopFn=void(*)();
using SnapshotFn=int(*)(char*,int);
RunFn run_fn=nullptr;
StopFn stop_fn=nullptr;
SnapshotFn snap_fn=nullptr;
SnapshotFn pose_fn=nullptr;
std::atomic<int> state{0}, result{0};
std::thread worker;
}
class EmbeddedProbe : public RefCounted {
    GDCLASS(EmbeddedProbe, RefCounted)
protected:
    static void _bind_methods() {
        ClassDB::bind_method(D_METHOD("inspect"), &EmbeddedProbe::inspect);
        ClassDB::bind_method(D_METHOD("start_match","directory"), &EmbeddedProbe::start_match);
        ClassDB::bind_method(D_METHOD("stop_match"), &EmbeddedProbe::stop_match);
        ClassDB::bind_method(D_METHOD("read_snapshot"), &EmbeddedProbe::read_snapshot);
        ClassDB::bind_method(D_METHOD("read_pose"), &EmbeddedProbe::read_pose);
    }
public:
    Dictionary inspect() {
        Dictionary r;
        if(!core) {
            core=dlopen("libfootball_core.so",RTLD_NOW|RTLD_LOCAL);
            if(core) {
                run_fn=reinterpret_cast<RunFn>(dlsym(core,"football_embedded_run"));
                stop_fn=reinterpret_cast<StopFn>(dlsym(core,"football_embedded_stop"));
                snap_fn=reinterpret_cast<SnapshotFn>(dlsym(core,"soccerhype_snapshot"));
                pose_fn=reinterpret_cast<SnapshotFn>(dlsym(core,"football_embedded_pose"));
            } else {
                const char* err=dlerror();
                r["error"]=String::utf8(err?err:"dlopen failed");
            }
        }
        r["pid"]=static_cast<int64_t>(getpid());
        r["loaded"]=core!=nullptr;
        r["run_symbol"]=run_fn!=nullptr;
        r["stop_symbol"]=stop_fn!=nullptr;
        r["snapshot_symbol"]=snap_fn!=nullptr;
        r["pose_symbol"]=pose_fn!=nullptr;
        r["state"]=state.load();
        r["result"]=result.load();
        struct rusage usage{};
        if(getrusage(RUSAGE_SELF,&usage)==0) {
            int64_t us=static_cast<int64_t>(usage.ru_utime.tv_sec)*1000000+usage.ru_utime.tv_usec;
            us+=static_cast<int64_t>(usage.ru_stime.tv_sec)*1000000+usage.ru_stime.tv_usec;
            r["process_cpu_us"]=us;
        }
        FILE* f=fopen("/proc/self/status","r");
        if(f) {
            char line[256];
            while(fgets(line,sizeof(line),f)) {
                long kb=0;
                if(sscanf(line,"VmRSS: %ld kB",&kb)==1) {r["process_rss_kb"]=static_cast<int64_t>(kb);break;}
            }
            fclose(f);
        }
        if(state.load()>=2 && worker.joinable()) worker.join();
        return r;
    }
    bool start_match(String directory) {
        inspect();
        if(!run_fn || !stop_fn || !snap_fn || state.load()!=0) return false;
        const std::string path=directory.utf8().get_data();
        state.store(1);
        worker=std::thread([path](){
            const int rc=run_fn(path.c_str());
            result.store(rc);
            state.store(rc==0?2:3);
        });
        return true;
    }
    void stop_match() { if(state.load()==1 && stop_fn) stop_fn(); }
    PackedByteArray read_pose() {
        PackedByteArray bytes;
        if(!pose_fn || state.load()!=1) return bytes;
        char data[8192];
        int n=pose_fn(data,sizeof(data));
        if(n<=0 || n>static_cast<int>(sizeof(data))) return bytes;
        bytes.resize(n);
        std::memcpy(bytes.ptrw(),data,n);
        return bytes;
    }
    String read_snapshot() {
        if(!snap_fn || state.load()==0) return "";
        std::vector<char> data(65536);
        const int n=snap_fn(data.data(),static_cast<int>(data.size()));
        if(n<=0 || n>=static_cast<int>(data.size())) return "";
        return String::utf8(data.data(),n);
    }
};
static void initialize(ModuleInitializationLevel level) {
    if(level==MODULE_INITIALIZATION_LEVEL_SCENE) GDREGISTER_CLASS(EmbeddedProbe);
}
static void uninitialize(ModuleInitializationLevel level) {
    if(level!=MODULE_INITIALIZATION_LEVEL_SCENE) return;
    if(state.load()==1 && stop_fn) stop_fn();
    if(worker.joinable()) worker.join();
}
extern "C" GDExtensionBool GDE_EXPORT embedded_probe_init(
    GDExtensionInterfaceGetProcAddress get_proc_address,
    GDExtensionClassLibraryPtr library,
    GDExtensionInitialization *initialization) {
    GDExtensionBinding::InitObject init(get_proc_address,library,initialization);
    init.register_initializer(initialize);
    init.register_terminator(uninitialize);
    init.set_minimum_library_initialization_level(MODULE_INITIALIZATION_LEVEL_SCENE);
    return init.init();
}
