// One stable-ABI binary for the Studio interpreter and Blender's embedded Python.
#define PY_SSIZE_T_CLEAN
#define Py_LIMITED_API 0x030C0000
#include <Python.h>

#include "mesh.hpp"

namespace {
using namespace molviz;

struct Buffer {
    Py_buffer view{};

    bool read(PyObject* obj, bool allow_single = false) {
        if (PyObject_GetBuffer(obj, &view, PyBUF_CONTIG_RO | PyBUF_FORMAT) != 0) return false;
        const bool single = view.format && !std::strcmp(view.format, "f") && view.itemsize == sizeof(float);
        const bool real = view.format && !std::strcmp(view.format, "d") && view.itemsize == sizeof(double);
        if (!(real || (allow_single && single)) || view.len < 0 || view.len % view.itemsize) {
            PyErr_SetString(PyExc_TypeError, allow_single
                ? "Expected a contiguous buffer of native floats or doubles."
                : "Expected a contiguous buffer of native doubles.");
            return false;
        }
        return true;
    }

    SamplesView values() const {
        return {static_cast<const char*>(view.buf), std::size_t(view.len / view.itemsize),
                view.itemsize == sizeof(float)};
    }

    ~Buffer() { if (view.obj) PyBuffer_Release(&view); }
};

template<class T> PyObject* bytes(const std::vector<T>& values) {
    return PyBytes_FromStringAndSize(reinterpret_cast<const char*>(values.data()),
                                     Py_ssize_t(values.size() * sizeof(T)));
}

PyObject* encode(const Points& points) { return bytes(points); }

template<class Face> PyObject* encode(const Mesh<Face>& mesh) {
    auto* vertices = bytes(mesh.vertices);
    if (!vertices) return nullptr;
    auto* faces = bytes(mesh.faces);
    auto* pair = faces ? PyTuple_Pack(2, vertices, faces) : nullptr;
    Py_DECREF(vertices);
    Py_XDECREF(faces);
    return pair;
}

// No Python APIs are called while the GIL is released. Buffers stay pinned
// until after the result is copied into Python-owned immutable storage.
template<class F> PyObject* compute(F work) {
    try {
        auto result = [&]() {
            struct Unlock {
                PyThreadState* state = PyEval_SaveThread();
                ~Unlock() { PyEval_RestoreThread(state); }
            } unlocked;
            return work();
        }();
        return encode(result);
    } catch (const std::bad_alloc&) {
        return PyErr_NoMemory();
    } catch (const std::exception& error) {
        PyErr_SetString(PyExc_ValueError, error.what());
        return nullptr;
    }
}

PyObject* py_spline(PyObject*, PyObject* args) {
    PyObject* p;
    int subdiv;
    Buffer points;
    if (!PyArg_ParseTuple(args, "Oi:spline", &p, &subdiv) || !points.read(p)) return nullptr;
    return compute([&] { return spline(points.values(), subdiv); });
}

PyObject* py_sweep(PyObject*, PyObject* args) {
    PyObject *p, *s;
    int sides;
    Buffer points, profiles;
    if (!PyArg_ParseTuple(args, "OOi:sweep", &p, &s, &sides) || !points.read(p) || !profiles.read(s))
        return nullptr;
    return compute([&] { return sweep(points.values(), profiles.values(), sides); });
}

PyObject* py_envelope(PyObject*, PyObject* args) {
    PyObject* p;
    double spacing, sigma, level;
    Buffer points;
    if (!PyArg_ParseTuple(args, "Oddd:envelope", &p, &spacing, &sigma, &level) || !points.read(p))
        return nullptr;
    return compute([&] { return envelope(points.values(), spacing, sigma, level); });
}

PyObject* py_volume(PyObject*, PyObject* args) {
    PyObject* p;
    Index shape;
    Transform t;
    double level;
    Buffer grid;
    if (!PyArg_ParseTuple(args, "O(iii)d(ddd)(ddd)(iii)i:volume",
                          &p, &shape[0], &shape[1], &shape[2], &level,
                          &t.origin[0], &t.origin[1], &t.origin[2],
                          &t.space[0], &t.space[1], &t.space[2],
                          &t.order[0], &t.order[1], &t.order[2], &t.stride) || !grid.read(p, true))
        return nullptr;
    return compute([&] { return volume(grid.values(), shape, level, t); });
}

PyMethodDef methods[] = {
    {"spline", py_spline, METH_VARARGS, "Sample a Catmull-Rom path."},
    {"sweep", py_sweep, METH_VARARGS, "Sweep ring sections along a path."},
    {"envelope", py_envelope, METH_VARARGS, "Compute a sparse Gaussian envelope."},
    {"volume", py_volume, METH_VARARGS, "Contour a sampled density volume."},
    {nullptr, nullptr, 0, nullptr},
};

PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "_mesh", "MOLVIZ geometry kernels.", -1, methods,
    nullptr, nullptr, nullptr, nullptr,
};

}  // namespace

PyMODINIT_FUNC PyInit__mesh() { return PyModule_Create(&module); }
