//! The Python root (stdlib, site-packages, the app): one zip per ABI, packed as the
//! "library" `lib/<abi>/libpyroot.so`, so that Google Play only delivers the one of the
//! device. Extracted on first launch and whenever it changes.

use std::{
    collections::BTreeSet,
    error::Error,
    fs::{self, File},
    io::{self, Read, Seek, SeekFrom},
    path::{Component, Path, PathBuf},
};

use zip::{CompressionMethod, ZipArchive};

#[cfg(target_arch = "aarch64")]
const ABI: &str = "arm64-v8a";
#[cfg(target_arch = "x86_64")]
const ABI: &str = "x86_64";
const NAME: &str = "libpyroot.so";
/// More does not help: storage is the limit.
const THREADS: usize = 4;

type Result<T> = std::result::Result<T, Box<dyn Error + Send + Sync>>;

/// A part of a file, read like a whole one: a zip stored in the APK, without copying it.
struct Slice {
    file: File,
    start: u64,
    len: u64,
    pos: u64,
}

impl Slice {
    fn open(location: &Location) -> io::Result<Self> {
        let mut file = File::open(&location.path)?;
        file.seek(SeekFrom::Start(location.start))?;
        Ok(Self {
            file,
            start: location.start,
            len: location.len,
            pos: 0,
        })
    }
}

impl Read for Slice {
    fn read(&mut self, buf: &mut [u8]) -> io::Result<usize> {
        let left = self.len.saturating_sub(self.pos).min(buf.len() as u64) as usize;
        let read = self.file.read(&mut buf[..left])?;
        self.pos += read as u64;
        Ok(read)
    }
}

impl Seek for Slice {
    fn seek(&mut self, to: SeekFrom) -> io::Result<u64> {
        let pos = match to {
            SeekFrom::Start(n) => Some(n),
            SeekFrom::End(n) => self.len.checked_add_signed(n),
            SeekFrom::Current(n) => self.pos.checked_add_signed(n),
        }
        .ok_or_else(|| io::Error::from(io::ErrorKind::InvalidInput))?;
        self.file.seek(SeekFrom::Start(self.start + pos))?;
        self.pos = pos;
        Ok(pos)
    }
}

struct Location {
    path: PathBuf,
    start: u64,
    len: u64,
}

/// Where this process's native libraries come from: in the APK (or a split of it), or
/// extracted by Android at installation (`useLegacyPackaging`).
fn locate() -> Result<Location> {
    let maps = fs::read_to_string("/proc/self/maps")?;
    let paths: BTreeSet<&str> = maps
        .lines()
        .filter_map(|line| line.find('/').map(|i| &line[i..]))
        .filter(|path| path.starts_with("/data/app/") || path.starts_with("/mnt/"))
        .collect();
    let entry = format!("lib/{ABI}/{NAME}");
    for path in paths {
        if let Some(end) = path.find(".apk") {
            let apk = PathBuf::from(&path[..end + 4]);
            let mut archive = ZipArchive::new(File::open(&apk)?)?;
            let Ok(root) = archive.by_name(&entry) else {
                continue;
            };
            if root.compression() != CompressionMethod::Stored {
                continue; // Android unpacked it, next to the other libraries
            }
            return Ok(Location {
                start: root.data_start(),
                len: root.size(),
                path: apk,
            });
        }
        let file = Path::new(path).with_file_name(NAME);
        if let Ok(meta) = fs::metadata(&file) {
            return Ok(Location {
                path: file,
                start: 0,
                len: meta.len(),
            });
        }
    }
    Err(format!("no {entry} in the app").into())
}

/// Extract the entries `first`, `first + THREADS`... of the zip.
fn extract(location: &Location, root: &Path, first: usize) -> Result<()> {
    let mut archive = ZipArchive::new(Slice::open(location)?)?;
    for i in (first..archive.len()).step_by(THREADS) {
        let mut entry = archive.by_index(i)?;
        // Only plain components: no `..`, no absolute paths, so an entry cannot escape `root`.
        let rel = PathBuf::from(entry.name());
        if !rel.components().all(|c| matches!(c, Component::Normal(_))) {
            return Err(format!("unsafe path in the Python root: {}", rel.display()).into());
        }
        let dest = root.join(rel);
        if entry.is_dir() {
            fs::create_dir_all(&dest)?;
            continue;
        }
        if let Some(parent) = dest.parent() {
            fs::create_dir_all(parent)?;
        }
        io::copy(&mut entry, &mut File::create(&dest)?)?;
    }
    Ok(())
}

/// Extract the Python root to `root`, unless this very zip already was; tells whether it
/// did. The stamp is the zip's directory (names, sizes and checksums of all its files).
pub fn ensure(root: &Path) -> Result<bool> {
    // the app and its background process may both start after an update
    if let Some(files) = root.parent() {
        fs::create_dir_all(files)?; // the first start: Android has not made it
    }
    let lock = File::create(root.with_extension("lock"))?;
    lock.lock()?;
    let location = locate()?;
    let archive = ZipArchive::new(Slice::open(&location)?)?;
    let mut directory = Slice::open(&location)?;
    directory.seek(SeekFrom::Start(archive.central_directory_start()))?;
    let mut bytes = Vec::new();
    directory.read_to_end(&mut bytes)?;
    // FNV-1a: not for security, the APK is signed
    let hash = bytes.iter().fold(0xcbf2_9ce4_8422_2325_u64, |h, b| {
        (h ^ u64::from(*b)).wrapping_mul(0x100_0000_01b3)
    });
    let stamp = format!("{hash:016x}-{}", location.len);
    let marker = root.join(".extracted");
    if fs::read_to_string(&marker).ok().as_deref() == Some(stamp.as_str()) {
        return Ok(false);
    }

    // a fresh tree: files of the previous version must not linger
    if root.exists() {
        fs::remove_dir_all(root)?;
    }
    fs::create_dir_all(root)?;
    std::thread::scope(|scope| {
        let location = &location;
        let workers: Vec<_> = (0..THREADS)
            .map(|first| scope.spawn(move || extract(location, root, first)))
            .collect();
        workers.into_iter().try_for_each(|w| {
            w.join()
                .unwrap_or_else(|_| Err("extraction panicked".into()))
        })
    })?;
    fs::write(&marker, stamp)?;
    Ok(true)
}
