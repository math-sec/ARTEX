package agent

// Passive hostname providers are fixed third-party sources. Their text is data,
// never a target instruction or an authorization to probe a host or IP.

import (
	"bufio"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
	"sync"
	"time"

	"golang.org/x/net/idna"
)

const (
	passiveSNITotalCap  = int64(3 << 30)
	passiveSNISingleCap = int64(5 << 28) // 1.25 GiB
	passiveHTTPBodyCap  = int64(32 << 20)
	passiveNameCap      = 20000
)

type passiveSNIProvider struct {
	name, path string
}

var passiveSNIProviders = []passiveSNIProvider{
	{"amazon", "sni-ip-ranges/amazon/ipv4_merged_sni.txt"},
	{"digitalocean", "sni-ip-ranges/digitalocean/ipv4_merged_sni.txt"},
	{"google", "sni-ip-ranges/google/ipv4_merged_sni.txt"},
	{"microsoft", "sni-ip-ranges/microsoft/ipv4_merged_sni.txt"},
	{"oracle", "sni-ip-ranges/oracle/ipv4_merged_sni.txt"},
}

var passiveSNIRefreshMu sync.Mutex
var passiveDNSLabel = regexp.MustCompile(`^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$`)

type passiveSourceResult struct {
	Source       string `json:"source"`
	Status       string `json:"status"`
	Matched      int    `json:"matched"`
	Error        string `json:"error,omitempty"`
	SHA256       string `json:"sha256,omitempty"`
	EvidencePath string `json:"evidence_path,omitempty"`
}

func passiveClient() *http.Client {
	return &http.Client{
		Timeout: 30 * time.Minute,
		CheckRedirect: func(*http.Request, []*http.Request) error {
			return errors.New("passive source redirect refused")
		},
	}
}

func passiveGet(ctx context.Context, client *http.Client, address string, max int64) ([]byte, error) {
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, address, nil)
	if err != nil {
		return nil, err
	}
	req.Header.Set("User-Agent", "ARTEX-passive-recon/1.0")
	res, err := client.Do(req)
	if err != nil {
		return nil, err
	}
	defer res.Body.Close()
	if res.StatusCode != http.StatusOK {
		return nil, fmt.Errorf("source returned HTTP %d", res.StatusCode)
	}
	data, err := io.ReadAll(io.LimitReader(res.Body, max+1))
	if err != nil {
		return nil, err
	}
	if int64(len(data)) > max {
		return nil, errors.New("passive source exceeds byte limit")
	}
	return data, nil
}

func passiveRemoteHash(ctx context.Context, client *http.Client, infoURL string) (string, error) {
	data, err := passiveGet(ctx, client, infoURL, 4096)
	if err != nil {
		return "", err
	}
	var info struct {
		Hashes struct {
			SHA256 string `json:"sha256"`
		} `json:"hashes"`
	}
	if err := json.Unmarshal(data, &info); err != nil {
		return "", err
	}
	if raw, err := hex.DecodeString(info.Hashes.SHA256); err != nil || len(raw) != sha256.Size {
		return "", errors.New("source did not publish a valid SHA-256")
	}
	return strings.ToLower(info.Hashes.SHA256), nil
}

func passiveFileHash(path string) (string, error) {
	f, err := os.Open(path)
	if err != nil {
		return "", err
	}
	defer f.Close()
	h := sha256.New()
	if _, err := io.Copy(h, f); err != nil {
		return "", err
	}
	return hex.EncodeToString(h.Sum(nil)), nil
}

func passiveCacheBytes(dir string) (int64, error) {
	entries, err := os.ReadDir(dir)
	if err != nil {
		return 0, err
	}
	var total int64
	for _, entry := range entries {
		if entry.IsDir() || !strings.HasSuffix(entry.Name(), ".txt") {
			continue
		}
		info, err := entry.Info()
		if err != nil {
			return 0, err
		}
		total += info.Size()
	}
	return total, nil
}

// refreshPassiveSNI keeps the previous verified snapshot if any update fails.
// The published ?info SHA-256 is checked against actual bytes, not an ETag.
func refreshPassiveSNI(ctx context.Context, client *http.Client, dir, sourceBase string, provider passiveSNIProvider) (string, string, string, error) {
	passiveSNIRefreshMu.Lock()
	defer passiveSNIRefreshMu.Unlock()
	if err := os.MkdirAll(dir, 0700); err != nil {
		return "", "", "", err
	}
	path := filepath.Join(dir, provider.name+".txt")
	checkPath := path + ".checked"
	if info, err := os.Stat(checkPath); err == nil && time.Since(info.ModTime()) < 24*time.Hour {
		if _, err := os.Stat(path); err == nil {
			if digest, err := os.ReadFile(checkPath); err == nil {
				return path, "cached", strings.TrimSpace(string(digest)), nil
			}
		}
	}
	remote, err := passiveRemoteHash(ctx, client, sourceBase+"/?info="+provider.path)
	if err != nil {
		if _, old := os.Stat(path); old == nil {
			return path, "stale", "", err
		}
		return "", "failed", "", err
	}
	if local, err := passiveFileHash(path); err == nil && local == remote {
		_ = os.WriteFile(checkPath, []byte(remote+"\n"), 0600)
		return path, "unchanged", remote, nil
	}
	total, err := passiveCacheBytes(dir)
	if err != nil {
		return "", "failed", remote, err
	}
	budget := min(passiveSNISingleCap, passiveSNITotalCap-total)
	if budget <= 0 {
		return path, "stale", remote, errors.New("SNI cache disk cap reached")
	}
	tmp, err := os.CreateTemp(dir, ".sni-download-*")
	if err != nil {
		return path, "stale", remote, err
	}
	defer os.Remove(tmp.Name())
	defer tmp.Close()
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, sourceBase+"/"+provider.path, nil)
	if err != nil {
		return path, "stale", remote, err
	}
	req.Header.Set("User-Agent", "ARTEX-passive-recon/1.0")
	res, err := client.Do(req)
	if err != nil {
		return path, "stale", remote, err
	}
	defer res.Body.Close()
	if res.StatusCode != http.StatusOK {
		return path, "stale", remote, fmt.Errorf("SNI source returned HTTP %d", res.StatusCode)
	}
	h := sha256.New()
	n, err := io.Copy(io.MultiWriter(tmp, h), io.LimitReader(res.Body, budget+1))
	if err != nil || n > budget {
		return path, "stale", remote, errors.New("SNI download failed or exceeded cache cap")
	}
	if actual := hex.EncodeToString(h.Sum(nil)); actual != remote {
		return path, "stale", remote, errors.New("SNI download SHA-256 mismatch")
	}
	if err := tmp.Sync(); err != nil {
		return path, "stale", remote, err
	}
	if err := tmp.Close(); err != nil {
		return path, "stale", remote, err
	}
	if err := os.Rename(tmp.Name(), path); err != nil {
		return path, "stale", remote, err
	}
	_ = os.WriteFile(checkPath, []byte(remote+"\n"), 0600)
	return path, "updated", remote, nil
}

func normalizePassiveHost(raw, apex string) string {
	h := strings.Trim(strings.ToLower(strings.TrimSpace(raw)), ",;[]")
	h = strings.TrimSuffix(h, ".")
	if strings.HasPrefix(h, "*.") {
		return "" // wildcard SAN is a pattern, not an observed concrete host
	}
	h, err := idna.Lookup.ToASCII(h)
	if err != nil || len(h) > 253 || strings.ContainsAny(h, " /:@*\t\r\n") {
		return ""
	}
	for _, label := range strings.Split(h, ".") {
		if !passiveDNSLabel.MatchString(label) {
			return ""
		}
	}
	if h == apex || strings.HasSuffix(h, "."+apex) {
		return h
	}
	return ""
}

func collectSNIHosts(path, apex string, hosts map[string]map[string]bool, source string) (int, error) {
	f, err := os.Open(path)
	if err != nil {
		return 0, err
	}
	defer f.Close()
	scanner := bufio.NewScanner(f)
	scanner.Buffer(make([]byte, 64<<10), 2<<20)
	count := 0
	for scanner.Scan() {
		line := scanner.Text()
		start := strings.Index(line, "-- [")
		if start < 0 {
			continue
		}
		end := strings.LastIndex(line, "]")
		if end <= start+4 {
			continue
		}
		for _, word := range strings.Fields(line[start+4 : end]) {
			h := normalizePassiveHost(word, apex)
			if h == "" {
				continue
			}
			if hosts[h] == nil {
				if len(hosts) >= passiveNameCap {
					return count, errors.New("passive hostname cap reached")
				}
				hosts[h] = make(map[string]bool)
			}
			if !hosts[h][source] {
				hosts[h][source] = true
				count++
			}
		}
	}
	return count, scanner.Err()
}

// A content-addressed apex result avoids scanning multi-gigabyte SNI snapshots
// again for repeated tasks. A new source digest naturally selects a new result.
func collectCachedSNIHosts(path, apex, source, digest, cacheDir string, hosts map[string]map[string]bool) (int, error) {
	if digest == "" {
		return collectSNIHosts(path, apex, hosts, source)
	}
	if err := os.MkdirAll(cacheDir, 0700); err != nil {
		return 0, err
	}
	cachePath := filepath.Join(cacheDir, source+"-"+apex+"-"+digest+".txt")
	if data, err := os.ReadFile(cachePath); err == nil && len(data) <= passiveNameCap*254 {
		return collectPassiveLines(data, apex, source, hosts)
	}
	count, err := collectSNIHosts(path, apex, hosts, source)
	if err != nil {
		return count, err
	}
	var names []string
	for name, providers := range hosts {
		if providers[source] {
			names = append(names, name)
		}
	}
	sort.Strings(names)
	tmp, err := os.CreateTemp(cacheDir, ".sni-apex-*")
	if err != nil {
		return count, nil // observation remains usable without this optimization
	}
	defer os.Remove(tmp.Name())
	if _, err := io.WriteString(tmp, strings.Join(names, "\n")); err != nil {
		tmp.Close()
		return count, nil
	}
	if err := tmp.Close(); err == nil {
		_ = os.Rename(tmp.Name(), cachePath)
	}
	return count, nil
}

func collectPassiveLines(data []byte, apex, source string, hosts map[string]map[string]bool) (int, error) {
	count := 0
	for _, line := range strings.Split(string(data), "\n") {
		h := normalizePassiveHost(line, apex)
		if h == "" {
			continue
		}
		if hosts[h] == nil {
			if len(hosts) >= passiveNameCap {
				return count, errors.New("passive hostname cap reached")
			}
			hosts[h] = make(map[string]bool)
		}
		if !hosts[h][source] {
			hosts[h][source] = true
			count++
		}
	}
	return count, nil
}

// cachePassiveAPI avoids exhausting providers' per-IP daily query limits when
// multiple workers ask about the same apex. An HTTP failure uses an older
// snapshot as stale evidence and never means "no hosts".
func cachePassiveAPI(ctx context.Context, client *http.Client, dir, key, address string) ([]byte, string, error) {
	if err := os.MkdirAll(dir, 0700); err != nil {
		return nil, "failed", err
	}
	path := filepath.Join(dir, key+".txt")
	if info, err := os.Stat(path); err == nil && info.Size() <= passiveHTTPBodyCap && time.Since(info.ModTime()) < 24*time.Hour {
		if data, err := os.ReadFile(path); err == nil {
			return data, "cached", nil
		}
	}
	data, err := passiveGet(ctx, client, address, passiveHTTPBodyCap)
	if err != nil {
		if old, readErr := os.ReadFile(path); readErr == nil && int64(len(old)) <= passiveHTTPBodyCap {
			return old, "stale", err
		}
		return nil, "failed", err
	}
	tmp, err := os.CreateTemp(dir, ".passive-api-*")
	if err != nil {
		return data, "uncached", err
	}
	defer os.Remove(tmp.Name())
	if _, err := tmp.Write(data); err != nil {
		tmp.Close()
		return data, "uncached", err
	}
	if err := tmp.Close(); err != nil {
		return data, "uncached", err
	}
	if err := os.Rename(tmp.Name(), path); err != nil {
		return data, "uncached", err
	}
	return data, "updated", nil
}

func passiveAPIURL(base, apex string) string {
	return base + url.QueryEscape(apex)
}
