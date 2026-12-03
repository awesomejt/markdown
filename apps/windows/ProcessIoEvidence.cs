using System.Runtime.InteropServices;
using System.Text.Json.Nodes;

namespace Markdown.Windows;

/// <summary>
/// Storage-read evidence for launch probes (WIN-003J): this process's hard page faults and
/// I/O counters. measure.py compares them across cold and warm series of the same build.
/// </summary>
internal static unsafe partial class ProcessIoEvidence
{
    [StructLayout(LayoutKind.Sequential)]
    private struct IO_COUNTERS
    {
        public ulong ReadOperationCount;
        public ulong WriteOperationCount;
        public ulong OtherOperationCount;
        public ulong ReadTransferCount;
        public ulong WriteTransferCount;
        public ulong OtherTransferCount;
    }

    private const int SystemProcessInformation = 5;
    private const uint StatusInfoLengthMismatch = 0xC0000004;
    // SYSTEM_PROCESS_INFORMATION (x64): NextEntryOffset at 0x00, HardFaultCount at 0x10,
    // UniqueProcessId at 0x50.
    private const int HardFaultCountOffset = 0x10;
    private const int UniqueProcessIdOffset = 0x50;

    [LibraryImport("kernel32.dll")]
    private static partial nint GetCurrentProcess();

    [LibraryImport("kernel32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static partial bool GetProcessIoCounters(nint process, IO_COUNTERS* counters);

    [LibraryImport("ntdll.dll")]
    private static partial uint NtQuerySystemInformation(int infoClass, void* buffer, uint length, uint* returned);

    public static JsonObject Report()
    {
        IO_COUNTERS io;
        if (!GetProcessIoCounters(GetCurrentProcess(), &io))
        {
            throw new InvalidOperationException("GetProcessIoCounters failed");
        }
        return new JsonObject
        {
            ["hard_faults"] = HardFaults(Environment.ProcessId),
            ["read_bytes"] = io.ReadTransferCount,
            ["read_operations"] = io.ReadOperationCount,
            ["other_bytes"] = io.OtherTransferCount,
        };
    }

    private static uint HardFaults(int processId)
    {
        if (nint.Size != 8) throw new PlatformNotSupportedException("process hard faults need the x64 layout");
        var length = 1u << 20;
        while (true)
        {
            var buffer = NativeMemory.Alloc(length);
            try
            {
                uint returned;
                var status = NtQuerySystemInformation(SystemProcessInformation, buffer, length, &returned);
                if (status == StatusInfoLengthMismatch)
                {
                    length = Math.Max(length * 2, returned + 65536);
                    continue;
                }
                if (status != 0) throw new InvalidOperationException($"NtQuerySystemInformation failed: 0x{status:X8}");
                var entry = (byte*)buffer;
                while (true)
                {
                    if (*(nint*)(entry + UniqueProcessIdOffset) == processId)
                    {
                        return *(uint*)(entry + HardFaultCountOffset);
                    }
                    var next = *(uint*)entry;
                    if (next == 0) throw new InvalidOperationException("current process not in the process list");
                    entry += next;
                }
            }
            finally
            {
                NativeMemory.Free(buffer);
            }
        }
    }
}
