"""S10-1 教学底座：教材册、节点、课标、外链、JSON 导入与课时作战室。"""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.security import hash_password
from app.models import LessonPlan, TeachingResource, User


def _login(client: TestClient, username: str = "teacher", password: str = "teacher123") -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
    )
    assert response.status_code == 200, response.text


def _create_volume(client: TestClient, **overrides) -> dict:
    payload = {
        "subject_name": "物理",
        "edition": "人教版",
        "grade_name": "高一",
        "name": "必修第一册",
        "code": "phy-b1",
        "sort_order": 1,
        "note": "测试教材册",
    }
    payload.update(overrides)
    response = client.post("/api/v1/teaching/curriculum/volumes", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def _import_payload() -> dict:
    return {
        "subject_name": "语文",
        "edition": "统编版",
        "volumes": [
            {
                "code": "yw-b1",
                "name": "必修上册",
                "grade_name": "高一",
                "sort_order": 1,
                "nodes": [
                    {
                        "code": "u1",
                        "title": "第一单元",
                        "node_type": "unit",
                        "keywords": "单元",
                        "sort_order": 1,
                        "children": [
                            {
                                "code": "1.1",
                                "title": "沁园春·长沙",
                                "node_type": "lesson",
                                "keywords": "诗歌,意象",
                                "standard_code": "YW-1.1",
                                "sort_order": 1,
                            },
                            {
                                "code": "1.2",
                                "title": "立在地球边上放号",
                                "node_type": "lesson",
                                "keywords": "现代诗",
                                "sort_order": 2,
                            },
                        ],
                    }
                ],
            }
        ],
        "standards": [
            {
                "code": "YW-1",
                "title": "语言建构与运用",
                "content": "积累语言材料，形成语感",
                "level": "核心素养",
                "sort_order": 1,
            },
            {
                "code": "YW-1.1",
                "title": "诗歌鉴赏",
                "content": "把握意象与情感",
                "level": "核心素养",
                "parent_code": "YW-1",
                "sort_order": 2,
            },
        ],
        "links": [
            {
                "provider": "smartedu",
                "title": "国家中小学智慧教育平台",
                "url": "https://basic.smartedu.cn/",
                "scope": "global",
                "keywords": "电子教材",
                "offline_hint": "离线时请直接访问平台首页检索",
                "sort_order": 1,
            },
            {
                "provider": "custom",
                "title": "册级备课入口",
                "url": "https://example.com/volume",
                "scope": "volume",
                "volume_code": "yw-b1",
                "keywords": "备课",
                "sort_order": 2,
            },
            {
                "provider": "custom",
                "title": "本课课件直达",
                "url": "https://example.com/lesson",
                "scope": "node",
                "volume_code": "yw-b1",
                "node_code": "1.1",
                "keywords": "课件",
                "sort_order": 3,
            },
        ],
    }


def test_curriculum_requires_login(client: TestClient) -> None:
    assert client.get("/api/v1/teaching/curriculum/meta").status_code == 401
    assert client.post("/api/v1/teaching/curriculum/import/preview", json={}).status_code == 401


def test_curriculum_crud_and_lesson_room(client: TestClient, teacher: User) -> None:
    _login(client)
    meta = client.get("/api/v1/teaching/curriculum/meta")
    assert meta.status_code == 200, meta.text
    assert meta.json()["subjects"] == []

    volume = _create_volume(client)
    assert volume["subject_name"] == "物理"
    assert volume["code"] == "phy-b1"

    duplicate = client.post(
        "/api/v1/teaching/curriculum/volumes",
        json={
            "subject_name": "物理",
            "edition": "人教版",
            "name": "必修第一册",
        },
    )
    assert duplicate.status_code == 400

    node_response = client.post(
        "/api/v1/teaching/curriculum/nodes",
        json={
            "volume_id": volume["id"],
            "code": "1.1",
            "title": "质点 参考系",
            "node_type": "lesson",
            "keywords": "质点,参考系",
            "standard_code": "STD-1.1",
            "sort_order": 1,
        },
    )
    assert node_response.status_code == 200, node_response.text
    node = node_response.json()

    self_parent = client.patch(
        f"/api/v1/teaching/curriculum/nodes/{node['id']}",
        json={"parent_id": node["id"]},
    )
    assert self_parent.status_code == 400

    standard_response = client.post(
        "/api/v1/teaching/curriculum/standards",
        json={
            "subject_name": "物理",
            "edition": "2017年版",
            "code": "STD-1.1",
            "title": "机械运动与参考系",
            "content": "理解质点模型和参考系的选择",
            "level": "必修",
            "sort_order": 1,
        },
    )
    assert standard_response.status_code == 200, standard_response.text

    invalid_link = client.post(
        "/api/v1/teaching/curriculum/links",
        json={
            "subject_name": "物理",
            "title": "坏链接",
            "url": "javascript:alert(1)",
            "scope": "global",
        },
    )
    assert invalid_link.status_code == 400

    missing_node_link = client.post(
        "/api/v1/teaching/curriculum/links",
        json={
            "subject_name": "物理",
            "title": "缺节点",
            "url": "https://example.com/a",
            "scope": "node",
        },
    )
    assert missing_node_link.status_code == 400

    global_link = client.post(
        "/api/v1/teaching/curriculum/links",
        json={
            "subject_name": "物理",
            "provider": "smartedu",
            "title": "智慧教育平台",
            "url": "https://basic.smartedu.cn/",
            "scope": "global",
            "offline_hint": "离线时手动访问",
        },
    )
    assert global_link.status_code == 200, global_link.text

    node_link = client.post(
        "/api/v1/teaching/curriculum/links",
        json={
            "subject_name": "物理",
            "provider": "custom",
            "title": "本课演示",
            "url": "https://example.com/demo",
            "scope": "node",
            "volume_id": volume["id"],
            "node_id": node["id"],
        },
    )
    assert node_link.status_code == 200, node_link.text
    node_link_data = node_link.json()
    assert node_link_data["volume_id"] == volume["id"]
    assert node_link_data["node_id"] == node["id"]

    # 切换为全局后应清空册与节点引用
    switched = client.patch(
        f"/api/v1/teaching/curriculum/links/{node_link_data['id']}",
        json={"scope": "global"},
    )
    assert switched.status_code == 200, switched.text
    assert switched.json()["volume_id"] is None
    assert switched.json()["node_id"] is None

    node_link_again = client.post(
        "/api/v1/teaching/curriculum/links",
        json={
            "subject_name": "物理",
            "provider": "custom",
            "title": "本课演示",
            "url": "https://example.com/demo",
            "scope": "node",
            "node_id": node["id"],
        },
    )
    assert node_link_again.status_code == 200, node_link_again.text

    meta = client.get("/api/v1/teaching/curriculum/meta").json()
    assert meta["subjects"] == [
        {
            "subject_name": "物理",
            "volume_count": 1,
            "node_count": 1,
            "standard_count": 1,
            "link_count": 3,
        }
    ]
    assert meta["total_volumes"] == 1

    room = client.get(
        "/api/v1/teaching/curriculum/lesson-room",
        params={"subject_name": "物理", "volume_id": volume["id"], "node_id": node["id"]},
    )
    assert room.status_code == 200, room.text
    room_data = room.json()
    assert room_data["volume"]["id"] == volume["id"]
    assert room_data["node"]["id"] == node["id"]
    assert [item["title"] for item in room_data["path"]] == ["质点 参考系"]
    assert room_data["standard_count"] == 1
    assert [item["title"] for item in room_data["standards"]] == ["机械运动与参考系"]
    assert [item["title"] for item in room_data["links"]] == [
        "本课演示",
        "智慧教育平台",
        "本课演示",
    ]
    assert [item["scope"] for item in room_data["links"]] == ["node", "global", "global"]
    assert room_data["search_keywords"][0] == "质点 参考系"

    mismatch = client.get(
        "/api/v1/teaching/curriculum/lesson-room",
        params={"subject_name": "语文", "volume_id": volume["id"]},
    )
    assert mismatch.status_code == 400

    # 删除节点应级联清理节点链接与子节点
    child = client.post(
        "/api/v1/teaching/curriculum/nodes",
        json={
            "volume_id": volume["id"],
            "parent_id": node["id"],
            "code": "1.1.1",
            "title": "质点模型",
            "node_type": "lesson",
        },
    ).json()
    child_link = client.post(
        "/api/v1/teaching/curriculum/links",
        json={
            "subject_name": "物理",
            "title": "子节点链接",
            "url": "https://example.com/child",
            "scope": "node",
            "node_id": child["id"],
        },
    )
    assert child_link.status_code == 200, child_link.text
    deleted = client.delete(f"/api/v1/teaching/curriculum/nodes/{node['id']}")
    assert deleted.status_code == 200
    nodes_after = client.get(f"/api/v1/teaching/curriculum/volumes/{volume['id']}/nodes").json()
    assert nodes_after == []
    links_after = client.get(
        "/api/v1/teaching/curriculum/links",
        params={"subject_name": "物理"},
    ).json()
    assert {item["title"] for item in links_after} == {"本课演示", "智慧教育平台"}

    # 删除教材册应清理册级链接
    volume_link = client.post(
        "/api/v1/teaching/curriculum/links",
        json={
            "subject_name": "物理",
            "title": "册级链接",
            "url": "https://example.com/volume",
            "scope": "volume",
            "volume_id": volume["id"],
        },
    )
    assert volume_link.status_code == 200, volume_link.text
    deleted_volume = client.delete(f"/api/v1/teaching/curriculum/volumes/{volume['id']}")
    assert deleted_volume.status_code == 200
    links_final = client.get(
        "/api/v1/teaching/curriculum/links",
        params={"subject_name": "物理"},
    ).json()
    assert {item["title"] for item in links_final} == {"本课演示", "智慧教育平台"}


def test_import_preview_commit_and_idempotence(client: TestClient, teacher: User) -> None:
    _login(client)
    payload = _import_payload()

    preview = client.post("/api/v1/teaching/curriculum/import/preview", json=payload)
    assert preview.status_code == 200, preview.text
    preview_data = preview.json()
    assert preview_data["committed"] is False
    assert preview_data["can_commit"] is True
    assert preview_data["errors"] == []
    assert preview_data["volumes"] == {"create": 1, "update": 0, "skip": 0}
    assert preview_data["nodes"] == {"create": 3, "update": 0, "skip": 0}
    assert preview_data["standards"] == {"create": 2, "update": 0, "skip": 0}
    assert preview_data["links"] == {"create": 3, "update": 0, "skip": 0}
    assert preview_data["subject_names"] == ["语文"]
    assert len(preview_data["samples"]) == 9

    commit = client.post("/api/v1/teaching/curriculum/import/commit", json=payload)
    assert commit.status_code == 200, commit.text
    commit_data = commit.json()
    assert commit_data["committed"] is True
    assert commit_data["volumes"] == preview_data["volumes"]
    assert commit_data["nodes"] == preview_data["nodes"]
    assert commit_data["standards"] == preview_data["standards"]
    assert commit_data["links"] == preview_data["links"]

    # 重复导入：全部跳过，不产生重复数据
    second_preview = client.post(
        "/api/v1/teaching/curriculum/import/preview",
        json=payload,
    ).json()
    assert second_preview["volumes"] == {"create": 0, "update": 0, "skip": 1}
    assert second_preview["nodes"] == {"create": 0, "update": 0, "skip": 3}
    assert second_preview["standards"] == {"create": 0, "update": 0, "skip": 2}
    assert second_preview["links"] == {"create": 0, "update": 0, "skip": 3}
    assert second_preview["can_commit"] is False

    volumes = client.get(
        "/api/v1/teaching/curriculum/volumes",
        params={"subject_name": "语文"},
    ).json()
    assert len(volumes) == 1
    volume_id = volumes[0]["id"]

    nodes = client.get(f"/api/v1/teaching/curriculum/volumes/{volume_id}/nodes").json()
    assert len(nodes) == 3
    by_code = {item["code"]: item for item in nodes}
    assert by_code["u1"]["parent_id"] is None
    assert by_code["1.1"]["parent_id"] == by_code["u1"]["id"]
    assert by_code["1.2"]["parent_id"] == by_code["u1"]["id"]

    standards = client.get(
        "/api/v1/teaching/curriculum/standards",
        params={"subject_name": "语文"},
    ).json()
    assert len(standards) == 2
    standard_by_code = {item["code"]: item for item in standards}
    assert standard_by_code["YW-1.1"]["parent_id"] == standard_by_code["YW-1"]["id"]
    assert standard_by_code["YW-1.1"]["edition"] == "统编版"

    links = client.get(
        "/api/v1/teaching/curriculum/links",
        params={"subject_name": "语文"},
    ).json()
    assert len(links) == 3
    link_by_title = {item["title"]: item for item in links}
    assert link_by_title["国家中小学智慧教育平台"]["scope"] == "global"
    assert link_by_title["册级备课入口"]["volume_id"] == volume_id
    assert link_by_title["本课课件直达"]["node_id"] == by_code["1.1"]["id"]
    assert link_by_title["本课课件直达"]["volume_id"] == volume_id

    # 修改标题并新增一个节点：预览应显示更新 + 新增
    payload["volumes"][0]["nodes"][0]["children"][0]["title"] = "沁园春·长沙（修订）"
    payload["volumes"][0]["nodes"][0]["children"].append(
        {
            "code": "1.3",
            "title": "红烛",
            "node_type": "lesson",
            "keywords": "现代诗,意象",
            "sort_order": 3,
        }
    )
    update_preview = client.post(
        "/api/v1/teaching/curriculum/import/preview",
        json=payload,
    ).json()
    assert update_preview["nodes"] == {"create": 1, "update": 1, "skip": 2}
    assert update_preview["can_commit"] is True
    update_commit = client.post(
        "/api/v1/teaching/curriculum/import/commit",
        json=payload,
    ).json()
    assert update_commit["nodes"] == update_preview["nodes"]
    final_nodes = client.get(f"/api/v1/teaching/curriculum/volumes/{volume_id}/nodes").json()
    assert len(final_nodes) == 4
    titles = {item["code"]: item["title"] for item in final_nodes}
    assert titles["1.1"] == "沁园春·长沙（修订）"
    assert titles["1.3"] == "红烛"


def test_import_validation_multi_subject_and_isolation(
    client: TestClient,
    teacher: User,
    session_factory: sessionmaker[Session],
) -> None:
    _login(client)

    empty = client.post("/api/v1/teaching/curriculum/import/preview", json={})
    assert empty.status_code == 200
    assert empty.json()["errors"]

    bad_payload = {
        "volumes": [{"name": "无学科册"}],
        "standards": [{"subject_name": "化学", "title": "缺少课标要点"}],
        "links": [
            {
                "subject_name": "化学",
                "title": "坏链接",
                "url": "ftp://example.com/a",
                "scope": "global",
            },
            {
                "subject_name": "化学",
                "title": "缺节点",
                "url": "https://example.com/b",
                "scope": "node",
                "volume_code": "missing",
                "node_code": "1.1",
            },
        ],
    }
    bad_preview = client.post(
        "/api/v1/teaching/curriculum/import/preview",
        json=bad_payload,
    ).json()
    assert bad_preview["can_commit"] is False
    assert len(bad_preview["errors"]) >= 3
    bad_commit = client.post(
        "/api/v1/teaching/curriculum/import/commit",
        json=bad_payload,
    )
    assert bad_commit.status_code == 400

    multi = {
        "volumes": [
            {
                "subject_name": "物理",
                "edition": "人教版",
                "code": "phy-b1",
                "name": "必修第一册",
                "nodes": [{"code": "1.1", "title": "质点 参考系"}],
            },
            {
                "subject_name": "化学",
                "edition": "人教版",
                "code": "chem-b1",
                "name": "必修第一册",
                "nodes": [{"code": "1.1", "title": "物质及其变化"}],
            },
        ]
    }
    commit = client.post("/api/v1/teaching/curriculum/import/commit", json=multi)
    assert commit.status_code == 200, commit.text
    assert set(commit.json()["subject_names"]) == {"物理", "化学"}
    physics = client.get(
        "/api/v1/teaching/curriculum/volumes",
        params={"subject_name": "物理"},
    ).json()
    chemistry = client.get(
        "/api/v1/teaching/curriculum/volumes",
        params={"subject_name": "化学"},
    ).json()
    assert [item["code"] for item in physics] == ["phy-b1"]
    assert [item["code"] for item in chemistry] == ["chem-b1"]

    # 第二个用户看不到第一个用户的教材数据
    with session_factory() as db:
        other = User(
            username="other",
            display_name="另一位教师",
            password_hash=hash_password("other123"),
        )
        db.add(other)
        db.commit()
    _login(client, "other", "other123")
    other_meta = client.get("/api/v1/teaching/curriculum/meta").json()
    assert other_meta["subjects"] == []
    other_volumes = client.get("/api/v1/teaching/curriculum/volumes").json()
    assert other_volumes == []
    steal = client.patch(
        f"/api/v1/teaching/curriculum/volumes/{physics[0]['id']}",
        json={"name": "改别人的"},
    )
    assert steal.status_code == 404


def test_lesson_room_matches_resources_plans_and_links(
    client: TestClient,
    teacher: User,
    session_factory: sessionmaker[Session],
) -> None:
    _login(client)
    with session_factory() as db:
        db.add_all(
            [
                TeachingResource(
                    owner_id=teacher.id,
                    title="函数的概念课件",
                    resource_type="courseware",
                    subject_name="数学",
                    description="含定义域与值域示例",
                    tags_json='["函数", "定义域"]',
                ),
                TeachingResource(
                    owner_id=teacher.id,
                    title="立体几何课件",
                    resource_type="courseware",
                    subject_name="数学",
                    description="空间向量",
                    tags_json='["立体几何"]',
                ),
                LessonPlan(
                    owner_id=teacher.id,
                    title="函数的概念 教案",
                    subject_name="数学",
                    key_points="函数定义与定义域",
                ),
                LessonPlan(
                    owner_id=teacher.id,
                    title="数列 教案",
                    subject_name="数学",
                    key_points="等差数列",
                ),
            ]
        )
        db.commit()

    payload = {
        "subject_name": "数学",
        "edition": "人教A版",
        "volumes": [
            {
                "code": "math-b1",
                "name": "必修第一册",
                "nodes": [
                    {
                        "code": "3.1",
                        "title": "函数的概念及其表示",
                        "node_type": "section",
                        "keywords": "函数,定义域",
                        "standard_code": "M-3.1",
                    },
                    {
                        "code": "3.2",
                        "title": "函数的基本性质",
                        "node_type": "section",
                        "keywords": "单调性",
                    },
                ],
            }
        ],
        "standards": [
            {
                "code": "M-3.1",
                "title": "函数概念",
                "content": "理解函数概念，会求定义域",
                "sort_order": 1,
            },
            {
                "code": "M-3.2",
                "title": "函数性质",
                "content": "单调性与奇偶性",
                "sort_order": 2,
            },
        ],
        "links": [
            {
                "provider": "custom",
                "title": "全局备课入口",
                "url": "https://example.com/global",
                "scope": "global",
                "sort_order": 2,
            },
            {
                "provider": "custom",
                "title": "册级入口",
                "url": "https://example.com/volume",
                "scope": "volume",
                "volume_code": "math-b1",
                "sort_order": 1,
            },
            {
                "provider": "custom",
                "title": "本课入口",
                "url": "https://example.com/node",
                "scope": "node",
                "volume_code": "math-b1",
                "node_code": "3.1",
                "sort_order": 9,
            },
            {
                "provider": "custom",
                "title": "别课入口",
                "url": "https://example.com/other",
                "scope": "node",
                "volume_code": "math-b1",
                "node_code": "3.2",
                "sort_order": 0,
            },
        ],
    }
    commit = client.post("/api/v1/teaching/curriculum/import/commit", json=payload)
    assert commit.status_code == 200, commit.text

    volume = client.get(
        "/api/v1/teaching/curriculum/volumes",
        params={"subject_name": "数学"},
    ).json()[0]
    nodes = client.get(f"/api/v1/teaching/curriculum/volumes/{volume['id']}/nodes").json()
    node = next(item for item in nodes if item["code"] == "3.1")

    room = client.get(
        "/api/v1/teaching/curriculum/lesson-room",
        params={"subject_name": "数学", "volume_id": volume["id"], "node_id": node["id"]},
    )
    assert room.status_code == 200, room.text
    data = room.json()

    assert [item["title"] for item in data["standards"]] == ["函数概念"]
    assert [item["title"] for item in data["links"]] == ["本课入口", "册级入口", "全局备课入口"]
    assert [item["title"] for item in data["resources"]] == ["函数的概念课件"]
    assert data["resource_count"] == 1
    assert data["subject_resource_count"] == 2
    assert [item["title"] for item in data["lesson_plans"]] == ["函数的概念 教案"]
    assert data["lesson_plan_count"] == 1
    assert data["subject_lesson_plan_count"] == 2
    assert "函数" in data["search_keywords"]

    # 只选册（不选节点）时：课标不过滤、册级与全局链接可用、资源为学科全部
    volume_only = client.get(
        "/api/v1/teaching/curriculum/lesson-room",
        params={"subject_name": "数学", "volume_id": volume["id"]},
    ).json()
    assert [item["title"] for item in volume_only["links"]] == ["册级入口", "全局备课入口"]
    assert [item["title"] for item in volume_only["resources"]] == [
        "函数的概念课件",
        "立体几何课件",
    ]
    assert volume_only["standard_count"] == 2
    assert volume_only["standards"] == []
