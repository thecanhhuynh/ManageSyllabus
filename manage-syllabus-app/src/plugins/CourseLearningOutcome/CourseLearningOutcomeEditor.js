import React, {useState, useEffect, useMemo, memo} from "react";
import {Input, Button, Tabs, InputNumber, Table} from "antd";
import {
  PlusOutlined,
  DeleteOutlined,
  InfoCircleOutlined,
} from "@ant-design/icons";
import {AppServices} from "../../services/AppServices";
import {useSyllabusStore} from "../../store/useSyllabusStore";
import {WarningAlert} from "../../components/common";

const {TextArea} = Input;

const EMPTY_ARRAY = [];

/**
 * Hàng hiển thị và chỉnh sửa nội dung cùng các cột tùy biến của một chuẩn đầu ra học phần (CLO).
 */
const CloItemRow = ({
  clo,
  coIdx,
  cloIdx,
  cloCustomCols = [],
  customValues = {},
  updateCustomValue,
  onContentChange,
  onRemove,
}) => {
  const rowId = clo.id || `clo_${coIdx}_${cloIdx}`;

  return (
    <div className="flex flex-col gap-2 p-4 border border-gray-100 bg-gray-50/50 rounded-xl group transition-colors hover:border-blue-200">
      <div className="flex gap-4 items-start w-full">
        <div className="bg-[#eff6ff] text-[#1890ff] border border-[#bfdbfe] font-bold px-3 py-1 rounded-md text-sm shrink-0 mt-1">
          CLO{coIdx + 1}.{cloIdx + 1}
        </div>
        <TextArea
          autoSize={{minRows: 2, maxRows: 4}}
          variant="borderless"
          placeholder="Thêm nội dung chuẩn đầu ra..."
          value={clo.content ?? ""}
          onChange={(e) => onContentChange(e.target.value)}
          className="p-0 text-sm font-normal text-[#1f2937] bg-transparent resize-none focus:bg-white focus:p-2 focus:rounded-md transition-all flex-1"
        />
        <div className="flex items-center gap-1 shrink-0">
          <Button
            type="text"
            danger
            icon={<DeleteOutlined />}
            onClick={onRemove}
            size="small"
            className="hover:bg-red-50 font-medium"
          >
            Xóa
          </Button>
          <InfoCircleOutlined className="text-gray-400" />
        </div>
      </div>

      {cloCustomCols.length > 0 && (
        <div className="mt-1 pt-2 border-t border-dashed border-gray-200 flex flex-wrap gap-3">
          {cloCustomCols.map((col) => {
            const valKey = `${col.id}_${rowId}`;
            const val =
              customValues[valKey] ?? customValues[col.id] ?? col.default_value ?? "";
            return (
              <div key={col.id} className="flex-1 min-w-[150px]">
                <div className="text-[10px] font-bold text-gray-400 uppercase tracking-wider mb-1">
                  {col.column_label}
                </div>
                <Input
                  placeholder={`Nhập ${col.column_label}...`}
                  className="w-full rounded-md text-sm font-normal text-gray-700"
                  value={val}
                  onChange={(e) => updateCustomValue(valKey, e.target.value)}
                />
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};

/**
 * Bảng ma trận ánh xạ và nhập trọng số (1–5) giữa các CLO với các chuẩn đầu ra chương trình (PLO) đã gán cho CO.
 */
const CloPloMatrix = ({
  cloReferenceData,
  coReferenceData,
  ploOptions,
  onMatrixCellChange,
}) => {
  const labelOverrides = useSyllabusStore((state) => state.labelOverrides) || {};
  const labels = labelOverrides.course_learning_outcomes || {};

  const assignedPloIdsGlobal = useMemo(() => {
    const ids = new Set();
    (coReferenceData || []).forEach((co) => {
      (co.programme_learning_outcomes || []).forEach((val) => {
        const id =
          typeof val === "object" && val !== null ? val.id || val.plo_id : val;
        if (id) ids.add(Number(id));
      });
    });
    return ids;
  }, [coReferenceData]);

  const displayPloOptions = useMemo(() => {
    return ploOptions.filter((plo) =>
      assignedPloIdsGlobal.has(Number(plo.value)),
    );
  }, [ploOptions, assignedPloIdsGlobal]);

  const matrixData = useMemo(() => {
    const rows = [];
    (cloReferenceData || []).forEach((co, coIdx) => {
      (co.clos || []).forEach((clo, cloIdx) => {
        rows.push({
          key: `${co.id || coIdx}-${clo.id || cloIdx}`,
          coId: co.id,
          coIdx,
          cloIdx,
          cloName: `CLO${coIdx + 1}.${cloIdx + 1}`,
          content: clo.content,
          plos: clo.plos || [],
        });
      });
    });
    return rows;
  }, [cloReferenceData]);

  if (matrixData.length === 0) return null;

  if (displayPloOptions.length === 0) {
    return (
      <WarningAlert
        message="Vui lòng ánh xạ Chuẩn đầu ra (PLO) cho các Mục tiêu học phần (CO) ở phần trên để Ma trận hiển thị."
        className="mt-8"
      />
    );
  }

  const columns = [
    {
      title: labels.col_clo || "CĐR học phần (CLO)",
      dataIndex: "cloName",
      width: 140,
      fixed: "left",
      render: (text) => <span className="font-bold text-blue-600">{text}</span>,
    },
    {
      title: labels.col_content || "Mô tả CĐR",
      dataIndex: "content",
      render: (text) => (
        <span className="text-xs font-normal text-gray-500 italic line-clamp-2">
          {text || "..."}
        </span>
      ),
    },
    ...displayPloOptions.map((plo) => ({
      title: (
        <div className="text-center text-xs text-gray-500">
          {labels.col_plo ? `${labels.col_plo} ${plo.value}` : `PLO${plo.value}`}
        </div>
      ),
      key: plo.value,
      width: 70,
      align: "center",
      render: (_, record) => {
        const parentCo = (coReferenceData || []).find(
          (c, idx) => c.id === record.coId || idx === record.coIdx,
        );
        let parentPloIds = [];
        if (parentCo?.programme_learning_outcomes) {
          parentPloIds = parentCo.programme_learning_outcomes.map((v) =>
            Number(typeof v === "object" && v !== null ? v.id || v.plo_id : v),
          );
        }

        const existing = (record.plos || []).find(
          (p) => Number(p.plo_id) === Number(plo.value),
        );
        const isPloValid = parentPloIds.includes(Number(plo.value)) || existing;

        if (!isPloValid) return <div className="text-gray-300">-</div>;

        return (
          <InputNumber
            min={1}
            max={5}
            value={existing?.rating || null}
            onChange={(val) =>
              onMatrixCellChange(record.coIdx, record.cloIdx, plo.value, val)
            }
            className="w-12 text-center text-blue-600 font-bold border-gray-200"
            controls={true}
          />
        );
      },
    })),
  ];

  return (
    <div className="bg-white border border-[#e2e8f0] rounded-[10px] p-4 mt-6">
      <div className="text-[14px] font-bold text-[#1f2937] mb-1">
        Ma trận chuẩn đầu ra (CLO - PLO)
      </div>
      <div className="text-[12px] text-[#6b7280] flex items-center gap-1.5 mb-3">
        <InfoCircleOutlined /> Chọn trực tiếp mức độ đóng góp (1–5) trên từng ô ma trận. Ô chưa gán hiển thị "-".
      </div>
      <Table
        dataSource={matrixData}
        columns={columns}
        pagination={false}
        size="middle"
        scroll={{x: "max-content"}}
        className="custom-matrix-table"
      />
    </div>
  );
};

/**
 * Trình chỉnh sửa chuẩn đầu ra học phần (CLO) phân theo từng mục tiêu (CO),
 * tự đồng bộ danh sách CO từ store và hiển thị ma trận CLO–PLO.
 */
const CourseLearningOutcomeEditor = ({item, basePath}) => {
  const [ploOptions, setPloOptions] = useState([]);

  const cloReferenceData = useSyllabusStore(
    (state) =>
      state.localBlocks[item.code]?.data?.reference_data || EMPTY_ARRAY,
  );

  const coReferenceData = useSyllabusStore(
    (state) =>
      state.localBlocks["objective_outcomes"]?.data?.reference_data ||
      state.localBlocks["objectives_and_outcomes"]?.data?.reference_data ||
      EMPTY_ARRAY,
  );

  const updateLocalBlock = useSyllabusStore((state) => state.updateLocalBlock);
  const customColumns = useSyllabusStore((state) => state.customColumns) || EMPTY_ARRAY;
  const customValues = useSyllabusStore((state) => state.customValues) || {};
  const updateCustomValue = useSyllabusStore((state) => state.updateCustomValue);

  const cloCustomCols = useMemo(() => {
    return customColumns.filter(
      (col) =>
        col.table_code === "course_learning_outcomes" && col.is_active !== false,
    );
  }, [customColumns]);

  useEffect(() => {
    const fetchPLOs = async () => {
      try {
        const res = await AppServices.getPLOs({page_size: 100});
        const dataArray = res.data?.results || res.data || [];
        setPloOptions(
          dataArray.map((plo) => ({
            label: plo.name || `PLO${plo.id}`,
            value: plo.id,
          })),
        );
      } catch (error) {
        console.error("Lỗi tải PLO", error);
      }
    };
    fetchPLOs();
  }, []);

  const coIdsKey = useMemo(() => {
    return (coReferenceData || [])
      .map((co) => co.id ?? co.content ?? "")
      .join(",");
  }, [coReferenceData]);

  useEffect(() => {
    if (!coReferenceData || coReferenceData.length === 0) return;

    const currentCloData =
      useSyllabusStore.getState().localBlocks[item.code]?.data
        ?.reference_data || [];

    let isChanged = false;

    const syncedCloData = coReferenceData.map((co) => {
      const existingCo = currentCloData.find(
        (c) => String(c.id) === String(co.id),
      );
      if (existingCo) return existingCo;
      isChanged = true;
      return {id: co.id, clos: []};
    });

    if (currentCloData.length !== syncedCloData.length) {
      isChanged = true;
    }

    if (isChanged) {
      updateLocalBlock(item.code, {reference_data: syncedCloData});
    }
  }, [coIdsKey, coReferenceData, item.code, updateLocalBlock]);

  const handleAddClo = (coIdx) => {
    const nextData = [...cloReferenceData];
    const targetCo = {...nextData[coIdx]};
    targetCo.clos = [...(targetCo.clos || []), {content: "", plos: []}];
    nextData[coIdx] = targetCo;
    updateLocalBlock(item.code, {reference_data: nextData});
  };

  const handleRemoveClo = (coIdx, cloIdx) => {
    const nextData = [...cloReferenceData];
    const targetCo = {...nextData[coIdx]};
    targetCo.clos = (targetCo.clos || []).filter((_, idx) => idx !== cloIdx);
    nextData[coIdx] = targetCo;
    updateLocalBlock(item.code, {reference_data: nextData});
  };

  const handleCloContentChange = (coIdx, cloIdx, newContent) => {
    const nextData = [...cloReferenceData];
    const targetCo = {...nextData[coIdx]};
    const nextClos = [...(targetCo.clos || [])];
    nextClos[cloIdx] = {...nextClos[cloIdx], content: newContent};
    targetCo.clos = nextClos;
    nextData[coIdx] = targetCo;
    updateLocalBlock(item.code, {reference_data: nextData});
  };

  const handleMatrixCellChange = (coIdx, cloIdx, ploId, val) => {
    const nextData = [...cloReferenceData];
    const targetCo = {...nextData[coIdx]};
    const nextClos = [...(targetCo.clos || [])];
    const targetClo = {...nextClos[cloIdx]};
    const newPlos = [...(targetClo.plos || [])];

    const existingIndex = newPlos.findIndex(
      (p) => Number(p.plo_id) === Number(ploId),
    );

    const isClear = val === null || val === undefined || val === "";
    if (isClear && existingIndex > -1) {
      newPlos.splice(existingIndex, 1);
    } else if (!isClear && existingIndex > -1) {
      newPlos[existingIndex] = {...newPlos[existingIndex], rating: val};
    } else if (!isClear) {
      newPlos.push({plo_id: ploId, rating: val});
    }

    targetClo.plos = newPlos;
    nextClos[cloIdx] = targetClo;
    targetCo.clos = nextClos;
    nextData[coIdx] = targetCo;
    updateLocalBlock(item.code, {reference_data: nextData});
  };

  const tabItems = cloReferenceData.map((coItem, coIdx) => ({
    key: String(coItem.id || coIdx),
    label: (
      <div className="font-bold text-center leading-tight">
        CO-{coIdx + 1}
        <br />
        <span className="text-xs font-normal text-gray-400">Nội dung</span>
      </div>
    ),
    children: (
      <div className="p-4 border border-[#e2e8f0] rounded-[10px] bg-white mt-1">
        <div className="flex justify-between items-center mb-4">
          <h4 className="m-0 font-bold text-[#1f2937] text-[15px]">
            Chuẩn đầu ra {coIdx + 1}
          </h4>
          <Button
            type="primary"
            size="small"
            onClick={() => handleAddClo(coIdx)}
            icon={<PlusOutlined />}
            className="h-8 px-3 rounded-lg font-medium"
          >
            Thêm CLO
          </Button>
        </div>

        <div className="flex flex-col gap-3">
          {(coItem.clos || []).map((clo, cloIdx) => (
            <CloItemRow
              key={clo.id ? `clo_${clo.id}` : `clo_${coIdx}_${cloIdx}`}
              clo={clo}
              coIdx={coIdx}
              cloIdx={cloIdx}
              cloCustomCols={cloCustomCols}
              customValues={customValues}
              updateCustomValue={updateCustomValue}
              onContentChange={(text) =>
                handleCloContentChange(coIdx, cloIdx, text)
              }
              onRemove={() => handleRemoveClo(coIdx, cloIdx)}
            />
          ))}
        </div>
      </div>
    ),
  }));

  return (
    <div className="w-full">
      {tabItems.length > 0 ? (
        <Tabs type="card" items={tabItems} className="saas-clo-tabs mb-8" />
      ) : (
        <WarningAlert
          compact
          message="Chưa có Mục tiêu (CO) nào được thiết lập ở mục trước."
          className="mb-8"
        />
      )}

      <CloPloMatrix
        cloReferenceData={cloReferenceData}
        coReferenceData={coReferenceData}
        ploOptions={ploOptions}
        onMatrixCellChange={handleMatrixCellChange}
      />
    </div>
  );
};

export default memo(CourseLearningOutcomeEditor);
