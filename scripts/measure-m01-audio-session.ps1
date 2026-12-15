param(
    [Parameter(Mandatory)][uint32]$GameProcessId,
    [Parameter(Mandatory)][string]$OutputPath,
    [ValidateRange(2,125)][int]$MaxSeconds = 115
)

$ErrorActionPreference = 'Stop'
Add-Type -TypeDefinition @'
using System;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Runtime.InteropServices;
using System.Threading;

namespace SanctuaryAudioAudit
{
    [ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]
    class DeviceEnumeratorClass { }

    [ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IDeviceEnumerator
    {
        void Enumerate(int flow, uint mask, out IntPtr collection);
        void GetDefaultEndpoint(int flow, int role, out IDevice device);
    }

    [ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IDevice
    {
        void Activate(ref Guid iid, uint context, IntPtr parameters, [MarshalAs(UnmanagedType.IUnknown)] out object result);
    }

    [ComImport, Guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface ISessionManager
    {
        void GetSession(ref Guid session, uint flags, out IntPtr control);
        void GetVolume(ref Guid session, uint flags, out IntPtr volume);
        void Enumerate(out ISessions sessions);
    }

    [ComImport, Guid("E2F5BB11-0570-40CA-ACDD-3AA01277DEE8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface ISessions
    {
        void GetCount(out int count);
        void GetSession(int index, [MarshalAs(UnmanagedType.IUnknown)] out object session);
    }

    [ComImport, Guid("BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface ISessionControl2
    {
        void GetState(out int state);
        void GetDisplayName(out IntPtr name);
        void SetDisplayName(IntPtr name, ref Guid context);
        void GetIconPath(out IntPtr path);
        void SetIconPath(IntPtr path, ref Guid context);
        void GetGrouping(out Guid grouping);
        void SetGrouping(ref Guid grouping, ref Guid context);
        void RegisterNotifications(IntPtr events);
        void UnregisterNotifications(IntPtr events);
        void GetIdentifier(out IntPtr identifier);
        void GetInstanceIdentifier(out IntPtr identifier);
        [PreserveSig] int GetProcessId(out uint processId);
    }

    [ComImport, Guid("C02216F6-8C67-4B5B-9D00-D008E73E0064"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IAudioMeter
    {
        void GetPeak(out float peak);
    }

    public static class Meter
    {
        private static object Find(ISessionManager manager, uint expected)
        {
            ISessions sessions;
            manager.Enumerate(out sessions);
            try
            {
                int count;
                sessions.GetCount(out count);
                for (int i = 0; i < count; ++i)
                {
                    object candidate;
                    sessions.GetSession(i, out candidate);
                    var control = candidate as ISessionControl2;
                    uint actual;
                    if (control != null && control.GetProcessId(out actual) == 0 && actual == expected)
                        return candidate;
                    Marshal.ReleaseComObject(candidate);
                }
                return null;
            }
            finally { Marshal.ReleaseComObject(sessions); }
        }

        public static void Run(uint gameProcessId, string path, int maxSeconds)
        {
            var enumerator = (IDeviceEnumerator)new DeviceEnumeratorClass();
            IDevice device;
            enumerator.GetDefaultEndpoint(0, 0, out device);
            object instance;
            var managerId = typeof(ISessionManager).GUID;
            device.Activate(ref managerId, 23, IntPtr.Zero, out instance);
            var manager = (ISessionManager)instance;
            object session = null;
            try
            {
                using (var process = Process.GetProcessById((int)gameProcessId))
                using (var stream = new FileStream(path, FileMode.CreateNew))
                using (var output = new StreamWriter(stream))
                {
                    output.WriteLine("utc,pid,session_peak");
                    var elapsed = Stopwatch.StartNew();
                    while (!process.HasExited && elapsed.Elapsed.TotalSeconds < maxSeconds)
                    {
                        if (session == null)
                        {
                            session = Find(manager, gameProcessId);
                            if (session == null) { Thread.Sleep(100); continue; }
                        }
                        var meter = session as IAudioMeter;
                        if (meter == null)
                            throw new InvalidOperationException("The game's audio session exposes no Windows peak meter.");
                        float peak;
                        meter.GetPeak(out peak);
                        output.WriteLine(string.Format(CultureInfo.InvariantCulture, "{0:O},{1},{2:G9}",
                            DateTime.UtcNow, gameProcessId, peak));
                        Thread.Sleep(35);
                    }
                    if (session == null)
                        throw new InvalidOperationException("The game did not open an audio session on the default render endpoint.");
                }
            }
            finally
            {
                if (session != null) Marshal.ReleaseComObject(session);
                Marshal.ReleaseComObject(manager);
                Marshal.ReleaseComObject(device);
                Marshal.ReleaseComObject(enumerator);
            }
        }
    }
}
'@

[SanctuaryAudioAudit.Meter]::Run($GameProcessId, $OutputPath, $MaxSeconds)
