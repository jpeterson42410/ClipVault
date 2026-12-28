import QtQuick

QtObject {
    id: api
    property string baseUrl: "http://localhost:8095"

    function cleanBase() {
        var u = (baseUrl || "http://localhost:8095").trim()
        while (u.endsWith("/")) {
            u = u.slice(0, -1)
        }
        return u
    }

    function request(method, path, bodyObj, onOk, onErr) {
        var xhr = new XMLHttpRequest()
        var url = cleanBase() + path
        xhr.open(method, url)
        xhr.timeout = 8000
        if (bodyObj !== null && bodyObj !== undefined) {
            xhr.setRequestHeader("Content-Type", "application/json")
        }
        xhr.onreadystatechange = function() {
            if (xhr.readyState !== XMLHttpRequest.DONE) return
            if (xhr.status >= 200 && xhr.status < 300) {
                var parsed = {}
                try {
                    parsed = xhr.responseText ? JSON.parse(xhr.responseText) : {}
                } catch (e) {
                    parsed = {}
                }
                if (onOk) onOk(parsed)
            } else {
                if (onErr) onErr("HTTP " + xhr.status)
            }
        }
        xhr.ontimeout = function() {
            if (onErr) onErr("Timeout")
        }
        xhr.onerror = function() {
            if (onErr) onErr("Offline")
        }
        if (bodyObj !== null && bodyObj !== undefined) {
            xhr.send(JSON.stringify(bodyObj))
        } else {
            xhr.send()
        }
    }

    function listClips(query, kind, pinnedOnly, onOk, onErr) {
        var parts = ["limit=80"]
        if (query && query.trim().length > 0) {
            parts.push("q=" + encodeURIComponent(query.trim()))
        }
        if (kind && kind.length > 0 && kind !== "all" && kind !== "pinned") {
            parts.push("kind=" + encodeURIComponent(kind))
        }
        if (pinnedOnly || kind === "pinned") {
            parts.push("pinned_only=1")
        }
        request("GET", "/api/clips?" + parts.join("&"), null, onOk, onErr)
    }

    function createClip(content, device, onOk, onErr) {
        request("POST", "/api/clips", { content: content, device: device || "KDE" }, onOk, onErr)
    }

    function togglePin(clipId, pinned, onOk, onErr) {
        request("PATCH", "/api/clips/" + clipId, { pinned: pinned }, onOk, onErr)
    }

    function deleteClip(clipId, onOk, onErr) {
        request("DELETE", "/api/clips/" + clipId, null, onOk, onErr)
    }

    function clearUnpinned(onOk, onErr) {
        request("POST", "/api/clips/clear", {}, onOk, onErr)
    }
}
